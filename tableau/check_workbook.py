"""Check a workbook against Tableau's own format rules: python tableau/check_workbook.py FILE

Tableau Desktop ships its file format as an XML schema. This reads the schema from the
copy installed on this Mac and runs xmllint with it, which finds the errors Tableau
would show when opening the file. It can't tell whether a chart looks right.
"""

import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

RESOURCES = "Tableau Desktop*.app/Contents/Resources/tablangres.rcc"


def find_schema() -> str:
    apps = sorted(Path("/Applications").glob(RESOURCES))
    if not apps:
        sys.exit("Tableau Desktop is not installed in /Applications")
    data = apps[-1].read_bytes()
    schemas = [match.group(0).decode() for match in
               re.finditer(rb"<xs:schema.*?</xs:schema>", data, re.S)]
    return max((s for s in schemas if re.search(r'\n  <xs:element name="workbook"', s)), key=len)


def apply_features(schema: str, features: set[str]) -> str:
    """Keep the schema parts for the features a workbook lists, as Tableau does.

    The parts look like <!--?IF Feature --> ... <!--?ELSE --> ... <!--?END -->.
    """
    kept, active = [], [True]
    for piece in re.split(r"(<!--\?\w+[^>]*-->)", schema):
        command = re.match(r"<!--\?(\w+)\s*(\w*)", piece)
        if not command:
            if all(active):
                kept.append(piece)
        elif command[1] == "IF":
            active.append(command[2] in features)
        elif command[1] == "ELSE":
            active[-1] = not active[-1]
        elif command[1] == "END":
            active.pop()
    schema = "".join(kept)
    # Parts defined in other files, which build_workbook.py doesn't use.
    schema = re.sub(r'<xs:import [^>]*/>|<xs:attribute(Group)? ref="(user|xml):[^>]*/>', "", schema)
    if 'name="FieldFolders-CT"' not in schema:
        schema = schema.replace("</xs:schema>", '<xs:complexType name="FieldFolders-CT"/></xs:schema>')
    return schema


def main() -> int:
    with zipfile.ZipFile(sys.argv[1]) as package:
        document = package.read(next(n for n in package.namelist() if n.endswith(".twb"))).decode()
    listed = re.search(r"<document-format-change-manifest>(.*?)</document", document, re.S)
    features = set(re.findall(r"<(\w+)", listed[1])) if listed else set()
    # One tag per line, so that error messages have a useful line number.
    document = document.replace("><", ">\n<")
    with tempfile.TemporaryDirectory() as folder:
        schema, workbook = Path(folder, "workbook.xsd"), Path(folder, "workbook.twb")
        schema.write_text(apply_features(find_schema(), features))
        workbook.write_text(document)
        result = subprocess.run(["xmllint", "--noout", "--schema", schema, workbook],
                                capture_output=True, text=True)
    print(re.sub(r"\S*/workbook\.twb:", "line ", result.stderr.replace(str(workbook), sys.argv[1])))
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
