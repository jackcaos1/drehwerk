// Drehwerk case: 1-8 KY-040 encoders with optional WS2812 rings on a (tilted) top panel, Pico inside.
// Everything is a parameter, see the Customizer panel in OpenSCAD (Window > Customizer).
//
// Parts (set "part"):
//   assembly   all parts in place, with ghosts of PCBs, knobs, rings and Pico, for checking
//   case       the shell, rotated so the top panel lies on the print bed (no supports needed)
//   lid        bottom plate with Pico standoffs
//   window     the diffuser windows (one per encoder), meant for translucent resin; needs use_window
//   fit_test   one encoder cell only: print this first to check hole and screw positions
//   print_all  case + lid side by side, ready to slice
//
// Values marked [est.] were read off the product picture of the KY-040, measure yours with
// calipers and adjust them. The fit_test part is meant for exactly that.

part = "assembly"; // [assembly, case, lid, window, fit_test, print_all]
$fn = 48;

/* [Layout] */
n_encoders = 4;      // 1..8
columns = 4;         // encoders per row
pitch_x = 33;        // centre distance between encoders, left-right (ring is 27 mm)
pitch_y = 33;        // centre distance between rows, front-back

/* [Case] */
wall = 2.4;
panel_t = 4;         // top panel thickness (made thicker automatically if a diffuser window needs the room)
lid_t = 3;
corner_r = 4;
tilt = 10;           // degrees, back edge higher; 0 = flat
edge_gap = 3;        // free space between the outermost part and the inner wall
front_clear = 2;     // free height under the hanging encoder PCBs
front_h_override = 0; // > 0: height of the panel underside at the front edge in mm (else automatic)

/* [Encoder KY-040] */
pcb_l = 26;          // PCB length (the side with the pin header on the short end)
pcb_w = 19;          // PCB width
pcb_t = 1.6;
axis_u = 10;         // shaft axis from the left PCB edge (header is on the right)  [est.]
axis_v = 12.5;       // shaft axis from the front PCB edge (the edge with the screw holes)  [est.]
hole_spacing = 14;   // distance between the two PCB holes  [est.]
hole_center_u =11.8;  // centre of the two holes, from the left PCB edge  [est.]
hole_edge_v = 4;   // hole centres from the front PCB edge  [est.]
body_h = 6.5;        // height of the metal body above the PCB  [est.]
pin_depth = 3;       // how far solder tails / pins reach below the PCB
thread_d = 7;        // bushing thread (M7)
thread_clear = 0.4;
thread_len = 7;      // threaded length above the body  [est.]
nut_t = 2;           // nut thickness
washer_t = 0.5;
pcb_rot = 90;        // 0/90/180/270: 90 points the pin header to the back, towards the Pico
pcb_screws = true;   // screw the PCB to standoffs under the panel (otherwise the nut alone holds it)
pcb_screw_d = 2.5;   // M2.5; the pilot hole is made 15 % smaller for self-tapping
standoff_d = 4.4;

/* [LED ring] */
use_rings = true;    // cut ring pockets
ring_outer = 27;
ring_inner = 12;
ring_h = 3;          // PCB plus LEDs, only for the ghost
ring_recess = 1.6;   // pocket depth without a window (the ring then sticks out of the panel)
ring_clear = 0.5;
ring_slot_w = 20;     // wire slot through the panel
ring_slot_l = 9;
ring_slot_r = 6.6;   // radius of the slot centre
ring_slot_angle = 180; // direction of the slot: 90 = back

/* [Diffuser window] */
use_window = false;  // cover each ring with a window, printed separately in translucent resin
window_t = 1.5;      // window thickness
window_gap = 0.3;    // air between ring and window
window_ledge = 1.2;  // the window rests on a ledge this wide around the ring pocket
window_tol = 0.2;    // window is this much smaller than its recess (glue or press fit)
window_hole_d = 9;   // centre hole for the bushing, must clear the thread and the knob shaft
window_floor = 1.5;  // minimum panel material under the ring pocket

/* [Pico] */
pico_inside = true;  // reserve a compartment behind the encoders
pico_l = 51;
pico_w = 21;
pico_t = 1;
pico_hole_dx = 47;
pico_hole_dy = 11.4;
pico_standoff_h = 4;
pico_standoff_d = 4.5;
pico_pilot_d = 1.7;  // for M2 self-tapping
pico_gap = 2;
usb_side = "right";  // [right, left] wall the micro-USB port points at
usb_overhang = 1.4;  // how far the USB jack sticks out of the board
usb_gap = 0.5;       // jack to wall
usb_w = 9.5;         // cutout size
usb_h = 4.5;
usb_z = 1.4;         // jack centre above the board

/* [Lid] */
lid_screw_d = 3;     // M3
lid_pilot_d = 2.5;
lid_screw_len = 8;   // pilot hole depth
screw_head_d = 6;
post_d = 7;
lid_lip = 1.2;       // alignment lip, 0 = none
lid_tol = 0.3;

/* [Preview] */
show_lid = true;
show_pcb = true;
show_knobs = true;
show_rings = true;
show_pico = true;
knob_d = 20;
knob_h = 16;

// ---------------------------------------------------------------------------------------------
// derived values
// ---------------------------------------------------------------------------------------------
function rot2(p, a) = [p[0] * cos(a) - p[1] * sin(a), p[0] * sin(a) + p[1] * cos(a)];

n_rows = ceil(n_encoders / columns);
n_cols = min(columns, n_encoders);

pcb_pts = [for (u = [-axis_u, pcb_l - axis_u], v = [-axis_v, pcb_w - axis_v]) rot2([u, v], pcb_rot)];
pcb_xmin = min([for (p = pcb_pts) p[0]]);
pcb_xmax = max([for (p = pcb_pts) p[0]]);
pcb_ymin = min([for (p = pcb_pts) p[1]]);
pcb_ymax = max([for (p = pcb_pts) p[1]]);

win = use_rings && use_window;
pocket_depth = win ? ring_h + window_gap + window_t : ring_recess;   // ring pocket plus window recess
pt = win ? max(panel_t, pocket_depth + window_floor) : panel_t;       // effective panel thickness
pocket_d = ring_outer + ring_clear;
recess_d = pocket_d + 2 * window_ledge;                               // window recess
ring_r = use_rings ? (win ? recess_d : pocket_d) / 2 : knob_d / 2;
ext_left = max(ring_r, -pcb_xmin);
ext_right = max(ring_r, pcb_xmax);
ext_front = max(ring_r, -pcb_ymin);
ext_back = max(ring_r, pcb_ymax);

x0 = wall + edge_gap + ext_left;      // first encoder
y0 = wall + edge_gap + ext_front;
rows_end = y0 + (n_rows - 1) * pitch_y + ext_back;
pico_zone = pico_inside ? pico_w + 2 * pico_gap : 0;

W = max(x0 + (n_cols - 1) * pitch_x + ext_right + edge_gap + wall,
        pico_inside ? pico_l + usb_overhang + usb_gap + 2 * wall + 2 * post_d + 6 : 0);
D = rows_end + edge_gap + pico_zone + wall;   // panel depth along the slope

under_depth = body_h + pcb_t + pin_depth;
front_h = front_h_override > 0 ? front_h_override : under_depth + front_clear;

ylo = -pt * sin(tilt);           // front of the footprint (world y)
yhi = D * cos(tilt);                  // back of the footprint
r_in = max(corner_r - wall, 0.5);

pico_x1 = usb_side == "right" ? W - wall - usb_gap - usb_overhang : wall + usb_gap + usb_overhang + pico_l;
pico_x0 = pico_x1 - pico_l;
pico_y1 = yhi - wall - pico_gap;
pico_y0 = pico_y1 - pico_w;

pr = post_d / 2;
pin = wall + pr - 0.5;                // post centre distance from the outer edge
post_pts = [
  [pin, ylo + pin], [W - pin, ylo + pin],
  // back posts: one beside the Pico, one in the far corner (away from the USB wall)
  usb_side == "right" ? [pico_x0 - 2 - pr, yhi - pin] : [pico_x1 + 2 + pr, yhi - pin],
  usb_side == "right" ? [pin, yhi - pin] : [W - pin, yhi - pin],
];

function enc_pos(i) = [x0 + (i % columns) * pitch_x, y0 + floor(i / columns) * pitch_y];

// ---------------------------------------------------------------------------------------------
// checks
// ---------------------------------------------------------------------------------------------
assert(n_encoders >= 1 && n_encoders <= 8, "1 to 8 encoders");
assert(pitch_x >= 2 * ring_r + 1, "pitch_x too small for the rings");
echo(str("panel ", W, " x ", D, " mm, front height ", front_h, " mm, tilt ", tilt, " deg"));
above_floor = thread_len - (pt - (use_rings ? pocket_depth : 0));   // bushing above the pocket floor
echo(str("panel thickness ", pt, " mm, bushing above the pocket floor: ", above_floor,
         " mm, washer + nut need ", washer_t + nut_t, " mm"));
if (above_floor < washer_t + nut_t)
  echo("WARNING: bushing too short for washer + nut, make the panel thinner");

// ---------------------------------------------------------------------------------------------
// helpers
// ---------------------------------------------------------------------------------------------
module rrect2d(xa, ya, xb, yb, r) {
  translate([xa + r, ya + r]) offset(r = r) square([xb - xa - 2 * r, yb - ya - 2 * r]);
}

// local frame (x right, y along the slope, z up, z = 0 = underside of the panel) -> world
module to_world() { translate([0, 0, front_h]) rotate([tilt, 0, 0]) children(); }

module panel_sheet(xa, ya, xb, yb, r, za, zb) {
  to_world() translate([0, 0, za]) linear_extrude(zb - za) rrect2d(xa, ya, xb, yb, r);
}
module floor_sheet(xa, ya, xb, yb, r, za, zb) {
  translate([0, 0, za]) linear_extrude(zb - za) rrect2d(xa, ya, xb, yb, r);
}

module outer_shape() {
  hull() {
    panel_sheet(0, 0, W, D, corner_r, 0, pt);
    floor_sheet(0, ylo, W, yhi, corner_r, 0, 0.01);
  }
}

module cavity() {
  hull() {
    panel_sheet(wall, wall, W - wall, D - wall, r_in, -0.01, 0);
    floor_sheet(wall, ylo + wall, W - wall, yhi - wall, r_in, -1, 0.01);
  }
}

// the two PCB screw holes of one encoder, in panel coordinates relative to the shaft axis
function hole_pts() = [for (s = [-1, 1]) rot2([-axis_u + hole_center_u + s * hole_spacing / 2, -axis_v + hole_edge_v], pcb_rot)];

module encoder_additions() {   // local frame, relative to the shaft axis
  if (pcb_screws) for (p = hole_pts())
    translate([p[0], p[1], -body_h]) cylinder(h = body_h + 0.5, d = standoff_d);
}

module encoder_cuts() {        // local frame, relative to the shaft axis
  translate([0, 0, -1]) cylinder(h = pt + 2, d = thread_d + thread_clear);
  if (use_rings) {
    translate([0, 0, pt - pocket_depth]) cylinder(h = pocket_depth + 1, d = pocket_d);
    if (win)   // wider recess on top of the ring; the step is the ledge the window rests on
      translate([0, 0, pt - pocket_depth + ring_h + window_gap]) cylinder(h = window_t + 1, d = recess_d);
    rotate([0, 0, ring_slot_angle]) translate([ring_slot_r, 0, pt / 2])
      cube([ring_slot_l, ring_slot_w, pt + 2], center = true);
  }
  if (pcb_screws) for (p = hole_pts())
    translate([p[0], p[1], -body_h - 0.1]) cylinder(h = 7, d = pcb_screw_d * 0.85, $fn = 24);
}

// ---------------------------------------------------------------------------------------------
// parts
// ---------------------------------------------------------------------------------------------
module case_world() {
  difference() {
    union() {
      difference() { outer_shape(); cavity(); }
      // lid posts: columns from the floor up to the panel, clipped to the outer shape
      intersection() {
        outer_shape();
        for (p = post_pts) translate([p[0], p[1], 0]) cylinder(h = front_h + D, d = post_d);
      }
      // PCB standoffs under the panel
      to_world() for (i = [0 : n_encoders - 1]) translate([enc_pos(i)[0], enc_pos(i)[1], 0]) encoder_additions();
    }
    to_world() for (i = [0 : n_encoders - 1]) translate([enc_pos(i)[0], enc_pos(i)[1], 0]) encoder_cuts();
    for (p = post_pts) translate([p[0], p[1], -1]) cylinder(h = lid_screw_len + 1, d = lid_pilot_d, $fn = 24);
    if (pico_inside) {   // micro-USB opening in the side wall
      zc = pico_standoff_h + pico_t + usb_z;
      translate([usb_side == "right" ? W - wall - 1 : -1, pico_y0 + pico_w / 2 - usb_w / 2, zc - usb_h / 2])
        cube([wall + 2, usb_w, usb_h]);
    }
  }
}

module lid() {
  difference() {
    union() {
      translate([0, 0, -lid_t]) linear_extrude(lid_t) rrect2d(0, ylo, W, yhi, corner_r);
      if (lid_lip > 0) difference() {
        linear_extrude(lid_lip) difference() {
          rrect2d(wall + lid_tol, ylo + wall + lid_tol, W - wall - lid_tol, yhi - wall - lid_tol, r_in);
          rrect2d(wall + lid_tol + 1.2, ylo + wall + lid_tol + 1.2, W - wall - lid_tol - 1.2, yhi - wall - lid_tol - 1.2, r_in);
        }
        for (p = post_pts) translate([p[0], p[1], -1]) cylinder(h = lid_lip + 2, d = post_d + 2 * lid_tol);
      }
      if (pico_inside) for (p = pico_holes())
        translate([p[0], p[1], 0]) cylinder(h = pico_standoff_h, d = pico_standoff_d);
    }
    if (pico_inside) for (p = pico_holes())
      translate([p[0], p[1], 0.8]) cylinder(h = pico_standoff_h, d = pico_pilot_d, $fn = 24);
    for (p = post_pts) {
      translate([p[0], p[1], -lid_t - 1]) cylinder(h = lid_t + 2, d = lid_screw_d + 0.4, $fn = 24);
      // countersink for the screw head
      translate([p[0], p[1], -lid_t - 0.01])
        cylinder(h = (screw_head_d - lid_screw_d) / 2 + 0.01, d1 = screw_head_d + 0.4, d2 = lid_screw_d + 0.4, $fn = 32);
    }
  }
}

function pico_holes() = [for (sx = [0, 1], sy = [0, 1])
  [pico_x0 + (pico_l - pico_hole_dx) / 2 + sx * pico_hole_dx, pico_y0 + (pico_w - pico_hole_dy) / 2 + sy * pico_hole_dy]];

module fit_test() {   // one encoder cell, top face down on the bed
  s = max(ring_outer, 2 * max(ext_left, ext_right, ext_front, ext_back)) + 6;
  rotate([180, 0, 0]) translate([0, 0, 0]) difference() {
    union() {
      translate([-s / 2, -s / 2, 0]) cube([s, s, pt]);
      encoder_additions();
    }
    encoder_cuts();
  }
}

// ---------------------------------------------------------------------------------------------
// ghosts for the assembly view
// ---------------------------------------------------------------------------------------------
module encoder_ghost() {   // local frame, relative to the shaft axis, panel underside at z = 0
  color("DimGray", 0.8) rotate([0, 0, pcb_rot]) translate([-axis_u, -axis_v, -body_h - pcb_t]) cube([pcb_l, pcb_w, pcb_t]);
  color("Silver") {
    translate([-6, -6, -body_h]) cube([12, 12, body_h]);
    cylinder(h = thread_len, d = thread_d);
    cylinder(h = 26 - body_h, d = 6);
  }
  if (show_knobs) color("Black", 0.85) translate([0, 0, max(pt, pt - (use_rings ? pocket_depth : 0) + washer_t + nut_t) + 1]) cylinder(h = knob_h, d = knob_d);
  if (show_rings && use_rings)
    color("DeepSkyBlue", 0.7) translate([0, 0, pt - pocket_depth]) difference() {
      cylinder(h = ring_h, d = ring_outer);
      translate([0, 0, -1]) cylinder(h = ring_h + 2, d = ring_inner);
    }
}

module window() {   // flat, print it as it lies
  difference() {
    cylinder(h = window_t, d = recess_d - window_tol);
    translate([0, 0, -1]) cylinder(h = window_t + 2, d = window_hole_d);
  }
}

module windows() {   // one per encoder in a row, for the resin printer
  assert(win, "set use_rings and use_window to get windows");
  for (i = [0 : n_encoders - 1]) translate([i * (recess_d + 3), 0, 0]) window();
}

module window_ghost() {   // local frame, relative to the shaft axis
  color("White", 0.4) translate([0, 0, pt - pocket_depth + ring_h + window_gap]) window();
}

module assembly() {
  color("LightSteelBlue") case_world();
  if (show_lid) color("SteelBlue") lid();
  if (show_pcb) to_world() for (i = [0 : n_encoders - 1]) translate([enc_pos(i)[0], enc_pos(i)[1], 0]) encoder_ghost();
  if (win) to_world() for (i = [0 : n_encoders - 1]) translate([enc_pos(i)[0], enc_pos(i)[1], 0]) window_ghost();
  if (show_pico && pico_inside)
    color("ForestGreen", 0.9) translate([pico_x0, pico_y0, pico_standoff_h]) cube([pico_l, pico_w, pico_t]);
}

// ---------------------------------------------------------------------------------------------
// output
// ---------------------------------------------------------------------------------------------
module case_print() {   // panel top face down, as it will be printed
  translate([0, D, pt]) rotate([180, 0, 0]) rotate([-tilt, 0, 0]) translate([0, 0, -front_h]) case_world();
}

if (part == "assembly") assembly();
else if (part == "case") case_print();
else if (part == "lid") translate([0, 0, lid_t]) lid();
else if (part == "fit_test") translate([0, 0, pt]) fit_test();
else if (part == "window") windows();
else if (part == "print_all") {
  case_print();
  translate([0, D + 12, lid_t]) lid();
}
