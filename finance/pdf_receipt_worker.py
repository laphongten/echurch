"""Resource-bounded, fail-closed static PDF parser. Run only as a subprocess."""
import io
import re
import resource
import sys
import warnings

MAX_BYTES = 10 * 1024 * 1024
MAX_OBJECTS = 10000
MAX_PAGES = 200
MAX_DECODED = 64 * 1024 * 1024

# Reject interactive, external, executable, encrypted and embedded content.
# Check parsed names, including escaped PDF names, not only raw byte patterns.
BLOCKED = frozenset({
    "/A", "/AA", "/OpenAction", "/JavaScript", "/JS", "/Launch", "/URI",
    "/GoToR", "/GoToE", "/SubmitForm", "/ImportData", "/RichMedia", "/Movie",
    "/Sound", "/Rendition", "/3D", "/XFA", "/AcroForm", "/Annots", "/Action",
    "/EmbeddedFiles", "/EmbeddedFile", "/Filespec", "/EF", "/AF", "/F",
    "/FFilter", "/FDecodeParms", "/Encrypt", "/Collection", "/Names",
    "/XRef", "/ObjStm", "/Prev", "/XRefStm", "/JBIG2Decode", "/JPXDecode",
    "/Crypt", "/PS", "/PostScript", "/Type3", "/Pattern", "/Shading",
    "/Metadata", "/PieceInfo", "/Perms", "/Legal", "/Requirements",
})
FILTERS = frozenset({"/FlateDecode", "/ASCII85Decode", "/ASCIIHexDecode",
                     "/DCTDecode", "/RunLengthDecode"})
CATALOG = frozenset({"/Type", "/Pages", "/PageLayout", "/PageMode", "/Lang",
                     "/ViewerPreferences", "/Version"})


def validate(blob):
    from pypdf import PdfReader
    from pypdf.generic import (ArrayObject, DictionaryObject, IndirectObject,
                               NameObject, StreamObject)
    if not re.match(rb"%PDF-1\.[0-7](?:\r\n|\r|\n)",blob):
        raise ValueError()
    # Single classic xref revision only; reject appended revisions and trailers.
    if blob.count(b"%%EOF") != 1 or blob.count(b"startxref") != 1:
        raise ValueError()
    end=re.search(rb"startxref\s+(\d+)\s+%%EOF\s*\Z",blob)
    if not end or not blob[int(end.group(1)):].startswith(b"xref"):
        raise ValueError()
    reader=PdfReader(io.BytesIO(blob),strict=True)
    if reader.is_encrypted or reader.xref_objStm or len(reader.pages) not in range(1,MAX_PAGES+1):
        raise ValueError()
    root=reader.trailer["/Root"]
    if not isinstance(root,DictionaryObject) or set(root)-CATALOG:
        raise ValueError()
    stack=[reader.trailer]
    refs=set()
    visited=set()
    decoded=0
    # Inspect even objects not referenced by the catalog.
    for gen, objects in reader.xref.items():
        for number, offset in objects.items():
            if number and offset:
                stack.append(IndirectObject(number,gen,reader))
                if len(stack)>MAX_OBJECTS:
                    raise ValueError()
    count=0
    while stack:
        obj=stack.pop()
        count+=1
        if count>MAX_OBJECTS*10:
            raise ValueError()
        if isinstance(obj,IndirectObject):
            key=(obj.idnum,obj.generation)
            if key in refs:
                continue
            refs.add(key)
            stack.append(obj.get_object())
            continue
        if isinstance(obj,NameObject) and str(obj) in BLOCKED:
            raise ValueError()
        if isinstance(obj,(DictionaryObject,ArrayObject)):
            if id(obj) in visited:
                continue
            visited.add(id(obj))
        if isinstance(obj,DictionaryObject):
            if any(str(key) in BLOCKED for key in obj):
                raise ValueError()
            stack.extend(obj.values())
            if isinstance(obj,StreamObject):
                filters=obj.get("/Filter",[])
                filters=filters if isinstance(filters,ArrayObject) else [filters]
                if any(str(f) not in FILTERS for f in filters):
                    raise ValueError()
                # Decode only the supported filter set within worker resource limits.
                data=obj.get_data()
                decoded+=len(data)
                if decoded>MAX_DECODED:
                    raise ValueError()
        elif isinstance(obj,ArrayObject):
            stack.extend(obj)


def main():
    # Limit address space, CPU, output and core dumps before importing the parser.
    resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
    resource.setrlimit(resource.RLIMIT_CPU,(3,3))
    resource.setrlimit(resource.RLIMIT_FSIZE,(0,0))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    blob=sys.stdin.buffer.read(MAX_BYTES+1)
    if not 0<len(blob)<=MAX_BYTES:
        return 1
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            validate(blob)
    except Exception:
        return 1
    return 0


if __name__=="__main__":
    sys.exit(main())
