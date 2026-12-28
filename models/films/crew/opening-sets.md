# Sets for the opening films (metres, Y up, floor y = 0, front +Z; "angle" = vertical camera angle)

film_ruined_room: nodes screen (pivot 0,.86,0; .56 x .42 m, UV 0..1, material `screen`), television, room (x -3.6..3.6, z -1.5..7.1), things, seats, rubble, house, city (z -20..-978), city_ground (street y -11.2).
 Pull-back, angle 37, aim z = 0: (0,.86,.34) aim (0,.86) | (.03,.90,1.0) aim (.03,.86) | (.06,1.0,2.0) aim (.05,.88) | (.10,1.25,3.8) aim (.10,.98) | (.18,1.70,6.2) aim (.18,1.10) | (.30,2.35,8.8) aim (.28,1.45) | (.45,3.05,11.4) aim (.38,2.0).
 Light: low warm sun shining from (3.5,1.35,-5), colour (1,.50,.25); sky violet down to orange; glow from the screen. Do not look down over the broken edge.

film_cinema: origin on the floor under the screen; hall x +-4.6, z -.9..13.8, ceiling 5.3, floor rises from z 3.4 to .78 at the back.
 Nodes: screen (0,2.72,0; 4.16 x 3.12, UV 0..1), curtain_left/right (-/+3.02,4.68,.42; scale X, 3.3 meets in the middle), fan (0,4.32,6.75; turns about Y), projector (0,2.16,11.62), reel_1 (.088,2.495,11.375) and reel_2 (.088,2.375,11.955) turn about X, film (hide when it tears), film_tail (hidden until the tear, then turns with reel_2), loudspeaker (-4.6,3.62,3.95), blind (window right wall z 3.3..4.6, y 2.1..3.6), hall, lamps, sign, pelmet, seats, posters, litter.
 Light: `lamps`, `sign` use lamp_glow; eight warm lamps x +-4.26, y 3.2, z 2.55/5.35/8.15/10.95; cool glow before the screen (0,2.7,1.6); cool lamp outside the window (5.8,3.9,3.7); faint fill (1.6,3.6,10.2). Keep the sky behind the window bright or hazy.
 Cameras: loudspeaker/posters (-1.2,2.3,5.0)>(-4.6,2.75,3.75) 48 | under the fan (.3,2.0,9.4)>(0,3.7,3.2) 58 | empty cinema (0,2.2,10.9)>(0,2.5,0) 50, stop before z 11.3 | projector (1.05,2.45,10.95)>(0,2.15,11.75) 48.

Reels: runtime/assets/classic/films/reels/<name>-<frame>.jpg, 1024x768, from 1. Rate per second:
 machine 6 @8, door 6 @6, vault_ad 4 @4, globe 16 @10, news_card 1, war_bonds 3 @4, robot 6 @6, car 24 @10, white_house 3 @4, leaving_title 1, rules 4 @4, eyes 4 @3, garden_kit 5 @3.
 "Leaving the Vault" is black and white, the first game's advertisements are in colour.

film_flattened_city: origin on the main road, which runs toward -Z; city x +-410, z 84..-584; crater (70,0,-330). Nodes ruins, street, rubble, ground, hills.
 Cameras: above (-70,95,95)>(10,0,-190) 42 | drift for the credits (90,60,40)>(-60,5,-170) 40 | half height (44,14,6)>(-24,3,-90) 45 | road (1.2,1.75,8)>(2.5,6.5,-80) 42 | low (-4.6,1.1,-26)>(3,4.5,-80) 40.
 Light: one sun from (-3.2,1.9,-1.2), pale sky, distance haze. Stay above 3 m near the ground picture, higher beyond x +-66.
