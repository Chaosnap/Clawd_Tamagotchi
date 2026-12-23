<p align="center"><img src="https://raw.githubusercontent.com/Chaosnap/Clawd_Tamagotchi/v1.0.0/docs/img/clawd_os.gif" width="800" alt="CLAWD.OS"></p>

一整个活着的像素世界，合成进一块 **Digilent Arty A7-35T**。电脑只当屏幕和键盘；关掉终端，世界继续运行。

An entire living pixel world, synthesized into a **Digilent Arty A7-35T**. The computer is only its screen and keyboard; close the terminal, and the world goes on.

## 下载 / Downloads

| | |
|---|---|
| **Source code** | 全部文件，两版比特流也在里面 / everything, both bitstreams included |
| `clawd_os_zh.bit` | 只要比特流：中文版 |
| `clawd_os_en.bit` | the bitstream alone: English |
| `SHA256SUMS` | 校验和 / checksums |

## 开始玩 / Play

需要板子、USB 线、[openFPGALoader](https://github.com/trabucayre/openFPGALoader)、Python 3 和 [kitty](https://sw.kovidgoyal.net/kitty/) 终端。解压 Source code，在里面运行（英文版用 `clawd_os_en.bit`）：

You need the board, its USB cable, openFPGALoader, Python 3 and the terminal kitty. Unpack the source code and run there (`clawd_os_en.bit` for English):

```bash
openFPGALoader -b arty_a7_35t release/clawd_os_zh.bit
```

```bash
python3 tools/play.py --window
```

这样只加载到 FPGA，断电就忘，不覆盖任何东西。想通电自动启动，先看[指南第 4 节](https://github.com/Chaosnap/Clawd_Tamagotchi/blob/v1.0.0/docs/GUIDE.zh.md)：那一步会覆盖板子 Flash 里现有的设计。

This goes into the FPGA only: it is gone at power-off, and nothing is overwritten. For a board that starts by itself see [`release/README.md`](https://github.com/Chaosnap/Clawd_Tamagotchi/blob/v1.0.0/release/README.md); that step overwrites the design in the board's flash.

想录一段演示：`python3 tools/present.py --window` 会自己带小克走遍各处、玩小游戏。 / For a film of it, `python3 tools/present.py --window` plays the game by itself.

## 如果你已经装过 12 月 23 日的版本 / If you have a version of 23 December

* 做饭、做东西、看服务器、看示波器或布置房间时走开，小克不会再一直等下去：40 秒没人按键，他就接着过自己的日子。
* 钓鱼时从咬钩起一直按住空格，线不会马上断（23:23 那版已经修好）。
* 原来的存档可以接着玩。

- Whoever goes away while Clawd cooks, builds something, reads the server's page, looks at the oscilloscope or furnishes the room no longer leaves him standing there for ever: 40 seconds after the last key he goes on with his own life.
- Fishing: holding Space from the bite on no longer snaps the line at once (already in the version of 23:23).
- Saved games go on.

## 测过什么 / What has been tested

每版各有 94 个自动玩家在仿真的芯片上玩过，中文版通过 90 个，英文版通过 92 个。所有小游戏、每扇门、每件能做的事、一直到结局的剧情、菜单和存档都通过了；没通过的只有很久不碰键盘的长时间测试，见下面的已知问题。真实的开发板和终端还没有系统地测过；如果在那里表现不一样，欢迎提 issue。

94 automatic players went through each version on the simulated chip; 90 passed in Chinese, 92 in English. Every mini game, every door, everything he can do, the story up to its ending, the menus and the saved games passed. What did not pass are the long tests in which nobody touches a key, see below. A real board and a real terminal have not been tested systematically yet; if something behaves differently there, please open an issue.

## 已知问题 / Known issue

时间调成八倍（SW1）又很久没人管时，小克可能把自己饿到 0：钟走得快了，他走路和做饭并不会变快。他只会不开心，不会死。口袋里有吃的时，按 BTN1 就能喂他；没有的话，带他去冰箱、菜园或河边。

With time running eight times as fast (SW1) and nobody there for long, Clawd can run out of food: the clock is faster, but he does not walk or cook any faster. It makes him unhappy, nothing worse. BTN1 feeds him if there is something to eat in his pockets; if not, take him to the fridge, the garden or the river.

## 版权 / Credits

小克（Clawd）是 Anthropic 的角色。这是一个非官方、非商业的同人项目，与 Anthropic 没有关联。主角的姿势、表情和服装灵感来源于 **鹿鹿（[@rullerzhou-afk](https://github.com/rullerzhou-afk)）** 的 [Clawd on Desk](https://github.com/rullerzhou-afk/clawd-on-desk)。

Clawd is a character of Anthropic. This is an unofficial, non-commercial fan project, not affiliated with or endorsed by Anthropic. Poses, expressions and costumes of the hero are inspired by [Clawd on Desk](https://github.com/rullerzhou-afk/clawd-on-desk) by **鹿鹿 ([@rullerzhou-afk](https://github.com/rullerzhou-afk))**. Details: [`NOTICE.md`](https://github.com/Chaosnap/Clawd_Tamagotchi/blob/v1.0.0/NOTICE.md).
