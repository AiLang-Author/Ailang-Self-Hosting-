# CAD timeline icons

59 icons, 32x32 viewBox, self-contained SVG (no fonts, no external refs).
Tuned for a dark UI (button bg ~#2B3442). Colors live at the top of gen_icons.py;
edit the palette and run `python3 gen_icons.py` to regenerate the whole set.

Color language: blue = body/geometry, light blue = sketch curves, orange = the feature/selected face,
yellow = construction, red = remove/cut, green = add/join.

| file | feature |
|---|---|
| sketch.svg | Sketch |
| line.svg | Line |
| rectangle.svg | Rectangle |
| circle.svg | Circle |
| arc.svg | Arc |
| polygon.svg | Polygon |
| spline.svg | Spline |
| fillet2d.svg | Sketch Fillet |
| trim.svg | Trim |
| offset_curve.svg | Offset Curve |
| project.svg | Project / Include |
| dimension.svg | Dimension |
| constraint.svg | Constraint |
| text.svg | Sketch Text |
| point.svg | Sketch Point |
| sketch_on_face.svg | Sketch on Face |
| body.svg | Solid Body |
| extrude.svg | Extrude |
| revolve.svg | Revolve |
| sweep.svg | Sweep |
| loft.svg | Loft |
| rail.svg | Loft with Rails |
| press_pull.svg | Press / Pull |
| hole.svg | Hole |
| thread.svg | Thread |
| fillet.svg | Fillet |
| chamfer.svg | Chamfer |
| shell.svg | Shell |
| draft.svg | Draft |
| combine_join.svg | Combine - Join |
| combine_cut.svg | Combine - Cut |
| combine_intersect.svg | Combine - Intersect |
| split_body.svg | Split Body |
| mirror.svg | Mirror |
| pattern_rect.svg | Rectangular Pattern |
| pattern_circ.svg | Circular Pattern |
| move.svg | Move / Copy |
| scale.svg | Scale |
| delete_face.svg | Delete Face |
| surface_patch.svg | Patch Surface |
| surface_extrude.svg | Extrude Surface |
| thicken.svg | Thicken |
| stitch.svg | Stitch |
| plane_offset.svg | Offset Plane |
| plane_angle.svg | Plane at Angle |
| plane_midplane.svg | Midplane |
| plane_tangent.svg | Tangent Plane |
| axis.svg | Construction Axis |
| construct_point.svg | Construction Point |
| measure.svg | Measure |
| section_analysis.svg | Section Analysis |
| component.svg | Component |
| import.svg | Import |
| export.svg | Export |
| parameters.svg | Parameters |
| status_error.svg | Feature Error (overlay) |
| status_warning.svg | Feature Warning (overlay) |
| status_suppressed.svg | Suppressed (overlay) |
| rollback_marker.svg | Rollback Marker |

Timeline mapping for your current items: Sketch -> sketch, Rect -> rectangle, Fillet2 -> fillet2d,
Sweep -> sweep, Loft -> loft, Rail -> rail, Revolve -> revolve, Extrude -> extrude, On Face -> sketch_on_face.
status_* and rollback_marker are meant to be drawn over or beside a timeline button.
