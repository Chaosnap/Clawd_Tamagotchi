# CLAWD.OS game design

*An entire living pixel world, synthesized into silicon.*

小克 (Clawd), the Claude crab, lives in a small house between a garden and the sea. He writes code, burns pancakes, fishes, solders gadgets
of doubtful use and slowly finds out that his whole world runs inside a chip. You can steer him, or just leave the board on your
desk and let him live. The world never stops: it runs from power-on, whether or not a terminal is watching.

What makes it a game and not a screensaver: things to earn (coins, skills, gadgets), people to get to know, six arcade games that feed the same economy,
and one mystery with an ending, the door to **The Die**.

## 1. World

A side view, 160 x 96 pixels per screen, 8 x 8 tiles. The maps form one line, so "walk left / walk right" is enough to find everything; three places hang off it through doors.

```
 LAB ─ STUDIO ─ ROOM ─ KITCHEN ─ GARDEN ─ FOREST ─ RIVER ─ BEACH (hidden)
  │                                         │ │
  └ THE DIE (hidden)                     SHOP MINE
```

| Id | Map | Tiles | What is there |
|---|---|---|---|
| 0 | ROOM | 20 x 12 | bed, bookshelf, window with the real sky, rug, lamp, plant, wall for posters, free floor for bought furniture |
| 1 | STUDIO | 20 x 12 | desk with two monitors, server rack with blinking LEDs, coffee machine, **arcade cabinet**, Kernel the cat's cushion |
| 2 | KITCHEN | 20 x 12 | stove, oven, fridge, table, sink, window, back door to the garden |
| 3 | LAB | 20 x 12 | workbench with soldering iron, oscilloscope, glass tank (**particle sandbox**), logic board (**circuit puzzle**), locked round door |
| 4 | SHOP | 20 x 12 | counter, shelves, tea corner, Pagu |
| 5 | GARDEN | 48 x 12 | house front, mailbox, 12 crop plots, pond, beehive, bench, fence |
| 6 | FOREST | 96 x 12 | trees, berry bushes, mushrooms, stump, owl tree, shop door, mine mouth. Plants are placed by the terrain generator |
| 7 | RIVER | 48 x 14 | bank, jetty, water with an underwater view, reeds, Otto's boat |
| 8 | MINE | 64 x 48 | generated anew for every descent: caves, ores, lava pockets, crystals |
| 9 | BEACH | 32 x 12 | shells, driftwood, lighthouse, tide pool; opens when Otto trusts you |
| 10 | DIE | 40 x 12 | circuit landscape, data creatures, the Oracle; live hardware counters as scenery |
| 11 | ARENA | 20 x 12 | Bug Hunt levels |
| 12 | TRACK | 64 x 12, wraps | Crab Runner, generated ahead of the camera |
| 13 | BOARD | 20 x 12 | Circuit Puzzle |
| 14 | TANK | 20 x 12 | Particle Sandbox frame |
| 15 | TITLE | 20 x 12 | night beach, logo |

**Time.** One world minute = 1 s at normal speed, a day = 24 minutes, a season = 4 days. Switch SW1 makes time run 8 times as fast. The sky, the light of every colour, NPC timetables, plants and creatures follow the clock.

**Weather** is a simulation, not a dice roll per map: a ring of 32 air cells drifts over the world from west to east with wind, picks moisture up over river and sea and loses it as rain, snow (winter) or thunder when it is saturated. What falls in the garden was seen over the beach before.
Rain waters the plots, fills the pond, makes Fern sing and the fish bite.

**Life.** Butterflies, fireflies, fish, birds, beetles and data motes are the creatures of `life_engine`: they eat the vegetation, breed with mutations, starve in winter. Fishing out the big ones leaves the small ones. Over days the population visibly changes; the forest sign shows statistics.

## 2. 小克

Needs 0..100: **fullness**, **energy**, **mood**. Growth: level and experience, five skills (code, cook, fish, make, garden), age in days. Personality: four sliders (curious, busy, social, gourmet) that start random and shift with what he does; they weight his decisions.

**On his own** (SW0 off, or 40 s without input) he picks what to do by utility: need, time of day, personality, novelty and a little chance; walks there through the maps and does it. **By hand** (SW0 on, or any key) you steer him: left/right walk, up = enter door, A = interact with what is marked, B = back / cancel, MENU = bag, build, status, save.

| Activity | Where | Animation | Effect |
|---|---|---|---|
| Code | desk | keyboard, floating terminal window with moving code lines, sweat drop when a bug appears | coins, code skill, -energy; sometimes a bug escapes → Bug Hunt |
| Read | bookshelf, bench | open book, page turns, eyes follow | mood, random skill |
| Sleep | bed | flat, eyes closed, Z particles, breathing slows with depth | energy; dreams |
| Eat | kitchen table | bites, crumbs | fullness |
| Coffee | coffee machine | cup, steam, eyes wide | energy now, less later |
| Cook | stove | pan toss, fire light, smoke when it burns | meal of a quality that depends on skill |
| Walk | outdoors | walk cycle, looks around, stops at creatures | mood, finds things |
| Fish | jetty | rod, float, strike | Fishing game |
| Arcade | cabinet | joystick rocking, screen glow | Crab Runner, Bug Hunt |
| Make | workbench | hammer or screwdriver | gadgets |
| Solder | workbench | iron, spark particles, blue light | electronic gadgets |
| Garden | plots | watering can, digging | crops |
| Explore | mine, forest edge | lantern, pickaxe | ores, fragments |
| Play music | bench, room | ukulele, note particles | mood, visitors listen |
| Small ones | anywhere | stretch, dance, wave, yawn, look at the player, sneeze, chase own shadow, stack pebbles | charm |

## 3. Neighbours, one hardware thread each

| Name | Who | Behaviour |
|---|---|---|
| Moss | snail, garden | needs half a day to cross the garden, leaves a shiny trail, waters flowers, remembers every gift |
| Pagu | hermit crab in a teapot, shop | opens 8-20 h, naps on the counter, haggles, changes the assortment daily |
| Pip | sparrow, everywhere | flies the mail in the morning, steals crumbs, lands on 小克 when he sits still |
| Otto | otter, river | fishes, floats on his back at noon, teaches, holds the way to the beach |
| Hoot | owl, forest, night only | asks riddles, lends books, sees things coming |
| Bolt | cleaning robot, studio and lab | dusts, gets stuck, recharges, once a week has an idea |
| Fern | frog, pond | sings in rain, predicts weather, jumps away when chased |
| Kernel | cat, studio | sleeps on whatever is warm, walks over the keyboard (random code), wants to be petted |
| Lumi | moth, night | flies to the brightest lamp, wherever that is |
| Null | ghost, midnight, rare | walks through walls, leaves `0x0000` footprints, harmless, lonely |
| Oracle | in The Die | knows the clock frequency; tells the player what this place is |

Everybody has a timetable, a place, a friendship value (0..5 hearts) and lines that depend on weather, time, friendship and events. Gifts raise friendship; at 3 hearts each gives a recipe, a gadget part or a key fragment.

## 4. Things

Around 40 items: raw food (berry, mushroom, carrot, pumpkin, wheat, egg, 6 fish), dishes (pancakes, soup, stew, sushi, pie), coffee; materials (wood, stone, copper, silicon, quartz, gold, wire, resistor, LED, chip, battery); seeds;
furniture (plant, poster, rug, floor lamp, aquarium, record player, fairy lights, bean bag) that can be placed on free tiles and really shines or moves; gadgets that change the world:

* **Lantern**: light in the mine and at night. **Watering bot**: walks the plots by itself. **Rain caller**: seeds the air above him. **Radio**: strange numbers at night. **Telescope**: shooting stars. **Music box**: visitors come. **Beacon**: assembled from four fragments, opens the round door.

## 5. Events

Rolled by the event thread from conditions, not from a list in order: shooting stars (clear night), power cut in the lab during thunder, escaped bugs, travelling merchant, parcel for the wrong address, rainbow after rain, first snow, mushroom ring, UFO that borrows Kernel, server overheats, dust storm of data motes,
midnight visit of Null, a whale in the river (once), 小克's birthday (every 12 days), a note from the player's last visit.
The last LED announces an event even without a terminal.

## 6. Arcade

All six use the same entities, physics, tiles, particles, lights, windows and pad. Each pays coins and has a best score in the save.

* **Crab Runner** (TRACK): run right, jump, duck; gaps, crates, birds; day turns to night while running; speed grows. Coins on arcs.
* **Bug Hunt** (ARENA): software bugs crawl out of a monitor and flee along a flow field; catch them with a net before they reach the kernel; bugs of types with different habits (crawler, jumper, splitter, heisenbug that vanishes when looked at).
* **Fishing** (RIVER): the fish are the real population. Cast, drift, sink the hook, wait for one to follow, strike in time, hold the line tension in the green zone.
* **Silicon Miner** (MINE): dig in four directions, ores, falling stones, lava, bats that find you through a flow field, lantern oil as clock, lift back up. Deepest level hides a fragment.
* **Circuit Puzzle** (BOARD): turn wires and gates so that the lamps show the wanted pattern; the circuit is evaluated live; 12 boards.
* **Particle Sandbox** (TANK): the cellular automaton as a toy: sand, water, oil, fire, plants, acid, lava, powder, seeds, with 小克 walking in it. Small tasks: grow a plant, make glass, put out a fire. Works with the mouse.
* **Crab Says**, on the board only: the four RGB LEDs show a colour sequence, repeat it on the four buttons. Playable with no terminal at all.

## 7. The mystery

Four fragments: from the biggest fish, the deepest mine level, the last circuit board and Hoot's riddles. Together they make the Beacon. The round door in the lab opens to **The Die**: circuit traces instead of grass, creatures made of bits, the live counters of the chip as signposts (threads awake, particles alive, bytes per second).
The Oracle explains that every NPC is a hardware thread and that the sun is a palette. 小克 thinks about it, shrugs, and asks whether there is coffee. Afterwards he can use the door to change one constant of nature per day (gravity, colour theme, speed of plants).

## 8. The board as part of the world

| Control | Function |
|---|---|
| SW0 | off: he lives on his own; on: manual control |
| SW1 | time x1 / x8 |
| SW2 | display look: normal / green LCD (long BTN2 cycles the other themes) |
| SW3 | LED mode: off = status lamps, on = night light (slow colours of the sky on all four) |
| BTN0..BTN3, a game or manual mode running | left, right, B, A |
| BTN0..BTN3, living on his own | pet him, feed him, lamp on/off, call him (he looks at you and waves) |
| hold BTN1+BTN2 | Crab Says |
| hold BTN0+BTN3 for 3 s | save to flash (asks first; LEDs count down) |

| Light | Meaning |
|---|---|
| LD4 (led0) | heartbeat; slow when asleep |
| LD5 (led1) | hunger: off, breathing, blinking |
| LD6 (led2) | tiredness: off, breathing, blinking |
| LD7 (led3) | something happened |
| RGB0 | sky colour of the moment, lightning included |
| RGB1 | mood: warm orange happy, green content, blue sad, pulse follows his heart |
| RGB2 | what he does: green flicker coding, fire cooking, blue sparks soldering, slow blue sleeping |
| RGB3 | weather and events |

## 9. Screen

Rows 0..47 show the world. Rows 48..49 are a quiet strip in cream on dark wood: name and level, three needs as short bars, coins, day, clock, weather, place; hints on the right.
Dialogue opens a window over the lower part of the picture with a name plate and typewriter text. Menus are cream panels with brown borders. Labels of places and "!"-marks are HUD sprites. No boxes full of numbers.

## 10. Threads

| Thread | Job |
|---|---|
| 0 | director: title, scenes, menus, dialogue, starts and ends mini games |
| 1 | 小克: body control, activities, autonomous decisions |
| 2 | clock, sky colours, light levels, weather ring |
| 3 | events and story |
| 4 | gaia: vegetation, plots, creature species, gathering spots |
| 5 | board: LEDs, buttons, switches, Crab Says |
| 6 | HUD strip and toasts |
| 7 | camera, map entry animation |
| 8..18 | neighbours |
| 19..23 | gadgets that act (watering bot), visitors |
| 24..31 | actors of the running mini game |

## 11. Save

512 words: needs, skills, personality, coins, items, plots, furniture, friendship, story flags, best scores, clock, weather, seeds of the world. Two slots in separate flash sectors, version, sequence number and checksum; the newer valid one is loaded at power-on.
Writing happens only after the player confirms in the menu or on the board. Automatic saving is off until the player switches it on.

## 12. Budgets

Code memory 16 384 words including strings and tables.

| Part | Words |
|---|---|
| library: text, windows, dialogue, menus, items, entities, maps | 2300 |
| clock, sky, weather, camera, HUD | 1300 |
| 小克: control, activities, decisions | 2000 |
| neighbours | 1700 |
| events, story, dreams | 1000 |
| garden, gathering, creatures | 900 |
| shop, crafting, build mode, save | 1100 |
| board lights and buttons, Crab Says | 600 |
| Runner 550, Bug Hunt 650, Fishing 550, Miner 900, Puzzle 750, Sandbox 450 | 3850 |
| reserve | 1600 |

Strings are counted inside the parts. Entities: 0 小克, 1..3 his props, 4..23 neighbours and their props, 24..31 scene objects (sun, moon, clouds, marks), 32..55 map objects and mini games, 56..63 HUD.
