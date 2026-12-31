// Elegant garden marker - print flat, no supports intended.
plant = "Thyme";
font = "Liberation Serif:style=Bold";
width = 90;
height = 34;
stake_length = 95;
thickness = 3.2;
relief = 0.8;
font_size = 13;
$fn = 64;

module rounded_rect(w,h,r) {
    hull() for(x=[-w/2+r,w/2-r], y=[-h/2+r,h/2-r])
        translate([x,y]) circle(r);
}
module outline() {
    rounded_rect(width,height,7);
    polygon([[-13,-height/2+5],[13,-height/2+5],
        [7,-height/2-9],[6,-height/2-stake_length+12],
        [0,-height/2-stake_length],[-6,-height/2-stake_length+12],
        [-7,-height/2-9]]);
}
module sprig() {
    hull() { translate([0,-10]) circle(.65); translate([0,10]) circle(.65); }
    for(i=[-6,0,6]) for(s=[-1,1])
        translate([s*2.8,i+1]) rotate(-s*45)
            scale([1.45,3.5]) circle(1);
}
module details() {
    difference() {
        rounded_rect(width-4,height-4,5);
        rounded_rect(width-6.4,height-6.4,3.8);
    }
    translate([-width/2+13,0]) sprig();
    translate([7,0]) text(plant,size=min(font_size,(width-34)/(max(1,len(plant))*.85)),font=font,halign="center",valign="center");
}
union() {
    color("DarkOliveGreen") linear_extrude(thickness) outline();
    color("Ivory") translate([0,0,thickness-0.05]) linear_extrude(relief+0.05) details();
}