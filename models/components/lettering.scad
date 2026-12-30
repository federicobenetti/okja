module lettering_2d(name, font, font_size) {
    text(name, size=font_size, font=font,
         halign="center", valign="center", $fn=48);
}
