# CLAWD.OS game design

*An entire living pixel world, synthesized into silicon.*

小克 (Clawd), the Claude crab, lives in a small house between a garden and the sea. He writes code, burns pancakes, fishes, solders gadgets of doubtful use and slowly finds out that his whole
world runs inside a chip. You can steer him, or just leave the board on your desk and let him live. The world never stops: it runs from power-on, whether or not a terminal is watching.

What makes it a game and not a screensaver: things to earn (coins, skills, clothes, spells, gadgets), people to get to know, seven small games that feed the same economy, and one mystery with an
ending, the door to **The Die**. This document describes what the scripts in `game/` do.

## 1. World

A side view, 160 x 96 pixels per screen, 8 x 8 tiles. The maps form one line, so "walk left, walk right" is enough to find everything; four places hang off it through doors.

```
 LAB ─ STUDIO ─ ROOM ─ KITCHEN ─ GARDEN ─ FOREST ─ RIVER ─ BEACH (hidden)
  │                                         │ │
  └ THE DIE (hidden)                     SHOP MINE
```

| Id | Map | Tiles | What is there |
|---|---|---|---|
| 0 | ROOM | 20 x 12 | bed, bookshelf, window with the real sky, lamp, toys, free floor for furniture |
| 1 | STUDIO | 20 x 12 | desk with two monitors, server rack (live counters of the chip), coffee machine, **arcade cabinet**, Kernel the cat's cushion |
| 2 | KITCHEN | 20 x 12 | fridge, sink, stove, table |
| 3 | LAB | 20 x 12 | workbench, oscilloscope, logic board (**circuit puzzle**), glass tank (**particle sandbox**; something always lives in it), locked round door |
| 4 | SHOP | 20 x 12 | inside a hollow tree: clothes, tea, trade, magic corner, Pagu |
| 5 | GARDEN | 56 x 12 | house front, mailbox, bench, 12 crop plots, pond, beehive, sign |
| 6 | FOREST | 96 x 12 | berry bushes, mushrooms, stump, owl tree, shop door, mine |
| 7 | RIVER | 48 x 16 | jetty, Otto's boat, water down to its bed: whoever walks off the end of the jetty finds out that crabs can do that |
| 8 | MINE | 64 x 48 | generated anew for every day and level: caves, ores, lava |
| 9 | BEACH | 32 x 12 | shells, driftwood, parasol, tide pool, lighthouse; opens when Otto trusts him |
| 10 | DIE | 40 x 12 | circuit landscape, posts that show what the chip is doing, the Oracle |
| 11..15 | ARENA, TRACK, BOARD, TANK, TITLE | | stages of the games, title picture |

**Time.** One minute of the world is one second at normal speed: a day lasts 24 minutes, a season four days. Switch SW1 makes time run eight times as fast. Sky, light, timetables, plants and animals follow the clock.

**Weather** is a simulation, not a dice roll: a ring of 32 air cells drifts over the world from west to east, picks up moisture over the sea, has to rise and rains out (snow in winter, thunder in heavy rain). What falls in the garden was over the beach before,
so the sign and the letters can give an honest forecast. Rain waters the plots and makes Fern sing.

**Life.** Minnows, big fish, butterflies, fireflies, birds, beetles, bees and small crabs are the creatures of `life_engine`: big fish, butterflies and beetles eat the vegetation, breed with mutations and starve; every hour one of each kind dies of old age, unless it is on the picture. Whoever fishes out the big ones leaves the small ones (measured with `sim/evolve.py`).
The sign in the garden counts them. Where a species has died out, a few new ones move in.

## 2. 小克

Fullness, energy and mood from 0 to 1000; level and experience; five skills (coding, cooking, fishing, making, gardening). What he has done often he likes to do again: habits are his personality.

**On his own** (after 40 s without a key, with SW0 off) he weighs for every activity: basic urge, needs, time of day, weather, habit, what he has just done, a little chance; walks there through the maps and does it.
**By hand** (any key, or SW0 on): arrows walk, the mark over a thing says what space does, up or space jumps where there is nothing to do, C opens his spells, Tab the menu. A click of the mouse strokes him; his eyes follow the pointer.

| Where | What he can do |
|---|---|
| Room | sleep (and dream), read, look out of the window, lamp, play, use the furniture |
| Studio | write code (coins; sometimes a bug escapes and runs for the arcade cabinet), coffee (four are too many), arcade, watch the server, stroke Kernel |
| Kitchen | fridge, wash up (bubbles), cook, eat |
| Lab | build something, oscilloscope, circuit puzzle, sandbox, round door |
| Shop | dress up, tea with Pagu, trade, learn magic |
| Garden | letters, music on the bench (whoever hears it dances), sow, water and harvest, pond, honey, sign |
| Forest | pick berries and mushrooms, stack stones, owl, mine |
| River, beach | fish, boat, shells, driftwood, parasol, tide pool, lighthouse |
| Anywhere | yawn, dance, sneeze, wave, juggle, soap bubbles, sing, laugh, sit down, ride a board, sweep, think, melt in the sun, float on a balloon, roll away |

**Animation.** He is a paper doll of up to eleven sprites (back, body, suit, eyes, mouth or glasses, hat, two arms, tool, sign over his head) that thread `puppet` puts together every tick from what the other scripts ask for: 11 bodies, 25 pairs of eyes, 16 arm poses, 52 hats, suits, glasses and things for the back,
tilt, sway and stretch in hardware. 32 clips (typing, reading, frying, soldering, digging, casting a spell …) are lists of such poses. That is why every activity works in every costume.

**Clothes.** 37 outfits: cook, wizard, astronaut, detective, ninja, bee, dinosaur, ghost, hologram and so on. Pagu sells most of them; the others are presents from neighbours or from the story. Some help: jets and wings let him glide, the hard hat protects from falling stones, the diver's helmet brings more bites, the wizard's hat makes magic free.

**Magic.** Nine spells, each costs one crystal at Pagu's magic corner: light, rain or shine, growth, giant, invisible, colours, frog, fireworks, time.

**Gadgets** from the workbench, one of each: *watering bot* (Bolt waters the plots in the morning), *lantern* (light at night and in the mine), *rain caller* (clouds in the evening, rain before he gets up), *radio* (strange messages at night).

**Furniture.** Plant, poster, rug, floor lamp, glass tank, record player, fairy lights, beanbag: can be put anywhere in the four rooms (menu, "furnish"); lamps really shine, the record player plays, the beanbag wants to be sat on.

## 3. Neighbours, one hardware thread each

| Name | Who | Behaviour |
|---|---|---|
| Moss | snail, garden | needs half a day to cross the garden and waters the plants she passes |
| Pagu | hermit crab in a teapot, shop | open from 8 to 20 h, sleeps at one |
| Pip | sparrow, outdoors | brings the post in the morning, then goes where something is going on; flies away when somebody runs |
| Otto | otter, river | fishes from the jetty, floats on his back at noon, knows the way to the beach |
| Hoot | owl, forest | sleeps by day, makes his round at night, asks riddles |
| Bolt | cleaning robot, studio and lab | gets stuck now and then |
| Fern | frog, pond | sings in the rain, jumps away when somebody runs |
| Kernel | cat, studio | sleeps where it is warm, walks over the keyboard while he writes code |
| Lumi | moth, night | flies to the lamp, whichever it is, his lantern included |
| Null | ghost, every third midnight | walks through walls |
| Oracle | in The Die | tells what this place is |

Everybody remembers: friendship from 0 to 100, one talk per day counts, gifts count more, favourite things most. Now and then somebody has a wish. Friends give clothes and recipes for a good mood.

## 4. Things

Forty items: raw food, dishes, coffee, materials from the mine and the beach, seeds, shells, letters, potion, four fragments, the beacon, a crown. Dishes and electronics are made at stove and workbench: a marker runs over a bar, stop it in the gold.
Better skills make the gold wider for him when he is alone. Pagu buys everything; what he sells changes daily.

## 5. Events

Thread `story` looks every hour what fits place, time and weather: a parcel on a balloon, thunder that blows the fuse, another crab on a walk, a UFO that wants to have a look at him, a whale in the river, voices on the radio, his birthday every twelve days, a present on the last morning of winter,
snowman and tree. The fourth lamp on the board calls when something has happened.

## 6. Games

All of them use the same entities, physics, tiles, particles, lights, windows and pad. They pay coins and skill, and the best results are kept.

| Game | Where | How |
|---|---|---|
| **Crab Runner** | cabinet | jump over what stands, duck under what flies; the track is built in front of him and forgotten behind him; coffee makes him unstoppable; bugs can be used as springboards |
| **Bug Hunt** | cabinet | bugs crawl out of the monitors and want to eat the kernel in the middle. Every bug is a hardware thread. Crawlers, jumpers, bugs that split in two, and the heisenbug, which nobody can catch while he looks at it. A big one every fifth build |
| **Fishing** | jetty | stop the marker for a long throw, choose the depth, strike at the bite, hold the line without breaking it. The fish are the real population of the river, their genes decide about their size |
| **Silicon Miner** | forest | dig, collect ores, avoid lava, bats (they find him with the flow field) and loose stones; the lamp burns down. Up the ladder to go home, down for the next level, X costs half of the ores |
| **Circuit Puzzle** | lab | turn wires and set switches until every lamp is lit. From the third board on with AND, OR and XOR gates, later with inverted ones, loops and wires that must stay dark. Boards are generated and always solvable; current flows live |
| **Particle Sandbox** | lab | thirteen materials that fall, flow, burn, grow, freeze and eat each other in a cellular automaton with 15 360 cells, 小克 hanging over it on a balloon. Four experiments; with Tab a second set of laws of nature, without gravity and without loss. Works with the mouse |
| **Crab Says** | board only | the four coloured lamps show a row, the buttons repeat it. Needs no terminal |

## 7. The mystery

Four fragments: from a really big fish, the fifth level of the mine, the twelfth circuit board and Hoot's riddles. Together they make the beacon that opens the round door in the lab to **The Die**: circuit traces instead of grass, posts that show how many threads are awake,
how many particles live and how many bytes leave per second. The Oracle explains who he is: thread one. He thinks about it, says "I see." and asks whether there is coffee.
Afterwards he can change three laws of nature on the Oracle's bench: gravity, colours and time.

## 8. The board as part of the world

From left to right the board has BTN3, BTN2, BTN1, BTN0 and SW3, SW2, SW1, SW0.

| Control | Function |
|---|---|
| SW0 | off: he lives on his own; on: always steered by hand |
| SW1 | time x8 |
| SW2 | green pocket-game colours |
| SW3 | night light: slow colours of the sky on all four coloured lamps |
| BTN3 BTN2 BTN1 BTN0, steering him | left, right, back, do |
| the same while he lives on his own | call him, lamp, feed him, stroke him |
| hold BTN2 while he lives on his own | next set of colours |
| BTN2 + BTN1 | Crab Says; inside a game: leave it |
| BTN3 + BTN0 for three seconds | save (the lamps count down) |

Games change the buttons: Runner duck, jump; Bug Hunt and mine left, right, jump, strike (left and right together: down); circuit left, right, down, turn; sandbox left, right, next material, pour.

| Light | Meaning |
|---|---|
| LD4 | heartbeat, slow when he sleeps |
| LD5 | hunger: off, breathing, blinking |
| LD6 | tiredness: off, breathing, blinking |
| LD7 | something has happened |
| RGB LD0 | the sky, lightning included |
| RGB LD1 | mood, beating like his heart: orange happy, green content, blue sad |
| RGB LD2 | what he does: green flicker for code, fire for cooking, blue sparks for soldering … |
| RGB LD3 | weather, stars at night |

## 9. Screen, menu, saved games

Rows 0..47 show the world. Rows 48 and 49 are a quiet strip in cream on dark wood: name and level, three needs, coins, place, weather, season, day, clock; below it what he is doing and what space would do.
Dialogue opens a window over the lower part of the picture with a portrait and typewriter text.

The title picture is the beach at night with the lighthouse; it offers *go on*, *new world*, *saved games* and *keys*, and after three minutes without a key he goes home and lives on by himself. Tab opens the menu: bag, about him, neighbours, furnish, saved games, settings, help, back to the title.

**Saved games.** Four places in the last 512 KB of the board's flash: three to choose from and one for the nights, each with two sectors that are written in turn. A place shows day, time and level; saving over one and emptying one asks first.
200 words are kept: everything that he has and knows, clock, weather, plots, furniture, records. A game saved by a program with other variables is recognised by its check number and ignored. The night save is off until the player switches it on.

## 10. Threads

| Thread | Job |
|---|---|
| 0 | director: title or world, who steers, what has to stop at once |
| 1 | 小克: by hand, on his own, games, menu, dialogue |
| 2 | clock, sky, light, weather |
| 3 | story and events |
| 4 | gaia: vegetation, plots, animals, what can be picked |
| 5 | board: lamps, buttons, switches, Crab Says |
| 6 | strip at the bottom |
| 7 | camera, fading, lamps, clouds |
| 8..18 | eleven neighbours |
| 19 | puppet: puts him together |
| 20 | spells that last |
| 21 | free |
| 22 | saving |
| 23 | notes that come up |
| 24..31 | actors of a game (every bug is one) |

## 11. Entities

64 sprites of up to 64 x 64 pixels. 0..7 belong to the map or to a game (furniture, posts), 8..18 are 小克, 19..29 the neighbours, 30 the sign over a neighbour, 31 snowman or tree, 32..35 sun, moon and clouds, 36..38 visitors and events, 39 the mark,
40..47 props of what he does, 48..51 menus, 52..63 icons. A game may use 0..7 and 40..63.

## 12. Budgets

| Memory | Used (Chinese / English) | of |
|---|---|---|
| Code | 19 970 / 20 234 words | 20 480 |
| Constants in the spare bits of the picture memory | 1 687 / 2 048 words | 2 048 |
| Data memory: variables and tables | 4 096 words | 4 096 |
| Tile maps | 12 016 words | 12 288 |
| Pictures | 14 112 words | 14 336 |
| Saved variables | 200 words | 512 |

About 18 400 instructions, of which 1 600 are shared pieces that the compiler has found by itself.
