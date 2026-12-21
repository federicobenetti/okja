// All dimensions are in mm. Centered in XY; bottom at Z=0.
module oval_base(width, depth, height) {
    linear_extrude(height)
        scale([width / 2, depth / 2]) circle(r=1, $fn=192);
}

module rectangular_base(width, depth, height, radius=2) {
    assert(width > 2*radius && depth > 2*radius);
    linear_extrude(height)
        offset(r=radius, $fn=64)
            square([width-2*radius, depth-2*radius], center=true);
}
