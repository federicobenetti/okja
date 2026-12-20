
import subprocess
import json
from pathlib import Path

# OpenSCAD executable
OPENSCAD = "/usr/bin/openscad"

# Template location
TEMPLATE = Path("nameplate_test.scad")

# Output directory
OUTPUT = Path("output")
OUTPUT.mkdir(exist_ok=True)

# Objects to generate
nameplates = [
    {"name": "Federico", "length": 100, "width": 25, "size": 14},
    {"name": "Rossana",  "length": 90,  "width": 25, "size": 14},
    {"name": "Daichi",   "length": 80,  "width": 25, "size": 14},
    {"name": "Koda",     "length": 70,  "width": 25, "size": 14},
]

# Generate each object
for item in nameplates:

    name = item["name"]

    output_file = OUTPUT / f"{name.lower()}.stl"

    command = [
        OPENSCAD,
        "-o", str(output_file),
        "-D", f"name={json.dumps(name)}",
        "-D", f"base_length={item['length']}",
        "-D", f"base_width={item['width']}",
        "-D", f"text_size={item['size']}",
        str(TEMPLATE)
    ]

    subprocess.run(command, check=True)

    print(f"Generated: {output_file}")

print("All nameplates generated!")