svg_path = "";
extrusion_height = 3;
scale_factor = 1;

linear_extrude(height=extrusion_height)
    scale([scale_factor, scale_factor])
        import(svg_path, center=true);
