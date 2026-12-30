width = 45;
depth = 18;
thickness = 3;
hole_diameter = 6;
shape = "rounded";
mode = "model";

module keyring_base() {
    if (shape == "round") {
        linear_extrude(thickness)
            hull() {
                translate([-(width-depth)/2, 0]) circle(d=depth, $fn=96);
                translate([ (width-depth)/2, 0]) circle(d=depth, $fn=96);
            }
    } else {
        linear_extrude(thickness)
            offset(r=4)
                square([width-8, depth-8], center=true);
    }
}

if (mode == "model") {
    difference() {
        keyring_base();
        translate([-(width/2-depth/2), 0, -0.1])
            cylinder(d=hole_diameter, h=thickness+0.2, $fn=96);
    }
} else {
    assert(mode == "measure");
}
