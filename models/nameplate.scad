use <bases.scad>

// Defaults make this file previewable in OpenSCAD. The Python engine
// computes the fitted width, scale and centering from actual text geometry.
name = "Federico";
base_type = "oval";
font = "Liberation Sans:style=Bold";
font_size = 12;
text_scale = 1;
text_center = [0,0];
base_width = 115;
base_depth = 24;
base_height = 2;
text_height = 2;
corner_radius = 2;
mode = "model"; // "measure" exports just the unscaled lettering.

module lettering_2d() {
    text(name, size=font_size, font=font,
         halign="center", valign="center", $fn=48);
}

module base() {
    if (base_type == "oval")
        oval_base(base_width, base_depth, base_height);
    else if (base_type == "rectangle")
        rectangular_base(base_width, base_depth, base_height, corner_radius);
    else assert(false, "Unsupported base type");
}

if (mode == "measure") {
    linear_extrude(1) lettering_2d();
} else {
    assert(mode == "model");
    union() {
        color("ivory") base();
        // Small overlap gives the slicer one continuous solid. Top Z is 4 mm
        // with default heights. Preview colors are not AMS assignments.
        color("darkgreen")
            translate([0,0,base_height-0.05])
                linear_extrude(text_height+0.05)
                    scale([text_scale,text_scale])
                        translate([-text_center[0],-text_center[1]])
                            lettering_2d();
    }
}
