# The game scripts

Everything that is a decision lives in `game/`: 4,000 lines of Pinch ([language](PINCH.md)), one program for 32 hardware threads.
This page says who owns what, so that a new neighbour, thing or game finds its place. What the player sees is described in [`../GAME_DESIGN.md`](../GAME_DESIGN.md).

## Files

Every file includes what it needs, so the whole program is the chain that starts at `main.pin`.

| Folder | Files | Content |
|---|---|---|
| `lib/` | `core` `text` `ui` | names of slots and threads, sprites, particles, lights; windows, number formats, dialogue, lists, notes |
| `world/` | `sky` `view` `gaia` `hud` | clock, seasons, weather; camera, light, doors; plants, creatures, things to pick up; the strip below the picture |
| `clawd/` | `life` `puppet` `clips` `hero` `acts` | what he has and can do; how his body, clothes and tools are put together; gestures; how he decides; every activity |
| `npc/` | `folk` `talk` | eleven neighbours, each on a thread of its own; what they say, want and give |
| `town/` | `shop` `magic` | clothes, furniture, tea, trade; spells |
| `story/` | `story` | chances of the hour, the long riddle, its ending |
| `ui/` | `title` `menu` `save` | title picture, menu, saved games |
| `play/` | `common` `runner` `bugs` `fishing` `miner` `circuit` `tank` | the mini games |
| `board/` | `board` | lamps, buttons and switches of the board, Crab Says |
| `gen/` | `regs` `assets` | written by `tools/regmap.py` and `tools/build_assets.py`, never by hand |

## Threads

| Thread | Function | Work |
|---|---|---|
| 0 `TH_MAIN` | `main` | sets everything up; then decides who steers, starts and ends the title, stops an activity when a key says so |
| 1 `TH_HERO` | `hero` | what he does; started again after every interruption |
| 2 `TH_TIME` | `time` | clock, sky, weather, hunger, plants |
| 3 `TH_STORY` | `chances` | looks every hour for something that fits place, time and weather |
| 4 `TH_GAIA` | `gaia` | creatures, plants, falling-sand water of the map on the screen |
| 5 `TH_BOARD` | `board` | the four buttons, four switches and eight lamps |
| 6 `TH_HUD` | `hud_loop` | the strip below the picture |
| 7 `TH_VIEW` | `viewer` | camera, light, doors, change of maps |
| 8..18 `TH_NPC` | `folk` | one neighbour each: needs, way, work, talk |
| 19 `TH_PUPPET` | `puppet` | puts his body together from ten sprites |
| 20 `TH_SPELL` | `spell` | the spell that is working |
| 21 | | free |
| 22 `TH_GUEST` | `saver`, `restarter` | writes the flash; starts the program again |
| 23 `TH_TOAST` | `notes` | short notes at the top |
| 24..31 `TH_ACTOR` | | up to eight independent actors of a mini game |

A thread that has nothing to do calls `wait(n)` and costs nothing. When the hero is interrupted his thread is killed (inside `lock`, so that nobody holds a half-written state) and started afresh; `tidy()` puts away whatever the activity had left.

## Entity slots

Later slots are painted over earlier ones.

| Slots | Owner |
|---|---|
| 0..7 `E_LOW` | furniture, things of a game, letters of the title |
| 8..18 | he: `E_HERO` (physics only, invisible), back, body, suit, eyes, face, hat, arms, item, emotion |
| 19..29 `E_NPC` | the neighbours |
| 30 | speech bubble |
| 31 `E_BOT`, `E_DECO` | what winter puts into his room and the garden |
| 32..35 | sun, moon, clouds |
| 36..38 `E_GUEST` | visitors of the story |
| 39 `E_MARK` | the mark over things that can be used |
| 40..47 `E_PROP` | things of an activity or a game |
| 48..63 `E_UI`, `E_ICON` | panels, pictures in lists |

## What survives

`persist var` variables lie at the start of the data memory and are saved, 200 words at the moment. `save_id()` is a check number of their names and sizes:
a saved game from a program with other saved variables is ignored instead of being misread. Both languages have the same number, so they share their saved games.

A place consists of two 64 KB sectors that are written in turn. The first page holds magic number, `save_id`, a running number, two check sums, and day, time and level for the list;
it is written last, so that a power cut never costs the game that was there before. `FBUF` survives RESET and `reboot()`; `FBUF[127]` tells the new start which world to go on with.

## How to add something

* **A thing**: a picture in `ITEMS` of `assets/sprites/props.py`, its name in `ITEMS` of `lib/text.pin`, its price in `PRICE` of `npc/talk.pin`; then `python3 tools/build_assets.py`.
* **A line for a neighbour**: a row in `LINES` of `npc/talk.pin` with the condition under which it fits (`ANY`, `WET`, `DARK`, `FRIEND` and so on).
* **An activity**: in `clawd/hero.pin` a name in the `ACT_` list, a row in `ACTS` (function, word for the key hint, word for the strip, how much hunger, tiredness and boredom call for it) and its place on a map; in `clawd/acts.pin` the function.
  It may be stopped at any `wait`; `tidy()` then puts away what all activities use, so anything else it shows has to go into those slots.
* **A chance**: a line in `chances()` of `story/story.pin` with map, time, weather and probability.
* **A mini game**: a file in `play/` on top of `common.pin`: `enter(map, x, y)`, `strip(keys)`, `steer` and `leap`, `over(record, text)`, `leave()`. The variable `grip` gives the board's four buttons their meaning.
  Actors run in the threads 24..31.
* **More room**: code and tables 20,480 words (`CODE_K`), pictures 14,336 words (`GFX_K`), maps 12,288 tiles (`WORLD_K`). The compiler prints what is left.

Every string is written `T("English", "中文")`; one build contains one language. At most 16 narrow special signs may be used in all strings together (they take the place of the control codes).
