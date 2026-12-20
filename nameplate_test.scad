
// NAMEPLATE - REUSABLE TEMPLATE

// Parameters controlled by Python
name = "FEDERICO";

base_length = 100;
base_width = 25;
base_height = 3;

text_height = 1.5;
text_size = 14;

// Geometry
union() {

    // Base
    cube([base_length, base_width, base_height]);

    // Text
    translate([
        base_length / 2,
        base_width / 2,
        base_height
    ])
    linear_extrude(height = text_height)
        text(
            name,
            size = text_size,
            font = "Liberation Sans:style=Bold",
            halign = "center",
            valign = "center"
        );
}