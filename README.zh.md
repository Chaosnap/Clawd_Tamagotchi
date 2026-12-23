# CLAWD.OS

> 一整个活着的像素世界，综合进一块硅片。

**[English](README.md)** · [上板与游玩指南](docs/GUIDE.zh.md) · [架构方案](docs/ARCHITECTURE.zh.md) · [性能与资源](docs/PERFORMANCE.zh.md) · [游戏设计（英文）](docs/GAME_DESIGN.md)

<p align="center"><img src="docs/img/clawd_os.gif" width="800" alt="标题画面，小克写代码，在花园散步，夜里的暴风雨，两个小游戏"></p>

CLAWD.OS 是一款完全跑在 FPGA 里的复古像素生活游戏。一块 **Digilent Arty A7-35T** 自己模拟世界、自己画画面，再把画好的 24 位彩色 ANSI 像素画从 USB 线送出来。
没有处理器板，没有显示屏，不用联网，不接任何外设：线那头的电脑只是一个终端和一把键盘。

主角小克是一只橘色小螃蟹，住在花园和大海之间的小屋里。他写代码、煎松饼、钓鱼、焊一些用处可疑的装置，然后慢慢发现，自己的整个世界都跑在一颗芯片里。
你可以操控他，也可以把板子摆在桌上，让他自己过日子。**世界从不暂停**：关掉终端它照样运行，板子上的八盏灯会告诉你他过得怎么样。

| | | |
|---|---|---|
| <img src="docs/img/studio_zh.png" alt="工作室"> | <img src="docs/img/kitchen_zh.png" alt="厨房"> | <img src="docs/img/garden_zh.png" alt="花园"> |
| 深夜写代码，猫会来帮忙 | 松饼：指针停在金色处才不会焦 | 十二块菜地，池塘，蜜蜂，还有会进化的蝴蝶 |
| <img src="docs/img/storm_zh.png" alt="暴风雨"> | <img src="docs/img/river_zh.png" alt="河边"> | <img src="docs/img/winter_zh.png" alt="冬天"> |
| 从海滩一路飘过来的天气 | 河里的鱼是真的，偶尔有更大的家伙 | 冬天有四天 |
| <img src="docs/img/shop_zh.png" alt="商店"> | <img src="docs/img/magic_zh.png" alt="魔法"> | <img src="docs/img/die_zh.png" alt="晶圆"> |
| 三十七套衣服，店主是住在茶壶里的寄居蟹 | 九种魔法 | 圆门后面的隐藏地图 |
| <img src="docs/img/runner_zh.png" alt="螃蟹快跑"> | <img src="docs/img/circuit_zh.png" alt="电路谜题"> | <img src="docs/img/tank_zh.png" alt="沙盒"> |
| 螃蟹快跑 | 电路谜题 | 粒子沙盒：15 360 格会流动的沙 |
| <img src="docs/img/bugs_zh.png" alt="捉虫"> | <img src="docs/img/mine_zh.png" alt="硅矿工"> | <img src="docs/img/talk_zh.png" alt="奥托"> |
| 捉虫 | 硅矿工：每天、每层的矿洞都不一样 | 奥托，钓鱼的行家 |

<sub>所有画面都由仿真中的芯片发出的字节解码而来（`sim/gallery.py`）。</sub>

## 开始玩

需要板子、USB 线、[openFPGALoader](https://github.com/trabucayre/openFPGALoader)、Python 3 和一个支持真彩色的终端；游戏是照着 [kitty](https://sw.kovidgoyal.net/kitty/) 做的。

```bash
openFPGALoader -b arty_a7_35t release/clawd_os_zh.bit      # 只加载到 FPGA，断电就忘
```

```bash
python3 tools/play.py --window                             # 自动找串口，打开大小合适的窗口
```

方向键走路，空格做右下角写着的事，Tab 打开菜单，C 施法，Ctrl-Q 离开。40 秒不碰键盘，他就自己过日子。
不开电脑怎么玩、怎样写进 Flash、怎样备份、出问题怎么办：看[指南](docs/GUIDE.zh.md)。
两版比特流都在 [`release/`](release) 里，也在 [Releases 页面](https://github.com/Chaosnap/Clawd_Tamagotchi/releases)上。

想录一段演示：`python3 tools/present.py --window` 会自己带小克走遍各处、玩小游戏，你只管录屏。它只按键和写画面下方的两行字幕，其余全部来自板子。

## 世界里有什么

* **十一位邻居**，每位独占一个硬件线程：要花半天才能穿过花园的蜗牛、送信的麻雀、出谜语的猫头鹰、会卡住的扫地机器人、专挑暖和地方睡的猫。
* **真的在进化**：每条鱼、每只蜜蜂和萤火虫都有十二位基因，决定颜色、速度、感官、饭量、作息和体型。蝴蝶、甲虫和大鱼会吃、会繁殖、会变异，会饿死也会老死。游戏里过一两天，它们的颜色就变了；总是钓走最大的鱼，河里就只剩小的（[试试看](sim/evolve.py)）。
* **天气是模拟出来的**：32 团空气绕着世界飘，在海上吸水，过山时下雨。花园里的告示牌真的能预报天气。
* **六个小游戏**，共用同一套引擎：螃蟹快跑、捉虫、钓鱼、硅矿工、电路谜题、粒子沙盒。另外还有只用开发板就能玩的“螃蟹说”。
* **可以得到的东西**：40 种物品、37 套衣服、9 种魔法、4 个装置、8 件家具、5 项技能、朋友，还有一个有结局的谜。
* **存档**放在板子自己的 Flash 里：三个位置加一个每晚自动档，写到一半断电也不会丢。硬件只碰得到 Flash 的最后 512 KB。

## 开发板也是世界的一部分

| | 他自己过日子时 | 由你操控时（SW0 拨上，或刚按过键） |
|---|---|---|
| BTN3 · BTN2 · BTN1 · BTN0 | 叫他 · 开关灯 · 喂他 · 摸他 | 左 · 右 · 返回 · 做 |
| 中间两个一起按 | “螃蟹说”：照着彩灯的顺序按 | 退出小游戏 |
| 外侧两个按住三秒 | 存档 | 存档 |

SW1 让时间快八倍，SW2 换成绿色掌机配色，SW3 把彩灯变成小夜灯。
LD4 是他的心跳，LD5 饿，LD6 困，LD7 有新鲜事。四盏 RGB 灯分别是天空、心情、他正在做的事、天气。

## 它是怎么做到的

```
 键盘 鼠标 ─▶ term_input ──┐                                 ┌─▶ 终端
 按键 开关 ─▶ input_ctrl ──┤                                 │
                           ▼                                 │
 30 Hz ─▶ sys_ctrl ─▶ entity_engine ─▶ claw_core ─▶ compositor ─▶ term_engine ─▶ uart_phy，2 Mbaud
              │         64 个精灵       32 个硬件线程   11 层，光照    窗口，只发变化
              │         物理            Pinch 脚本                     ANSI 编码
              └─▶ particle_engine │ life_engine │ ca_engine │ palette_engine │ path_engine      （全部同时运行）
                  512 粒子          384 只生物     160×96      256 色           流场
```

* **重复几千次的事做成引擎，只决定一次的事写成脚本。** 七个引擎是专用逻辑，其中五个和脚本同时工作；决定由 `claw_core` 来做，这是为这个游戏设计的桶形处理器，32 个线程每个时钟轮换，谁也不用等谁。
* **自己的语言和编译器。** 3 400 行 *Pinch*（一种像 C 的小语言），由一个只用标准库的 Python 程序编译成 18 位指令，正好填满块 RAM 的宽度。
* **光就是调色板。** 黄昏、闪电、水面波光只改终端的颜色表，一个像素都不重发。
* **只发变化。** 芯片记得终端上显示着什么，滚动交给终端自己做，每个格子挑最省字节的写法。整屏 7.4 KB，小螃蟹走一步约 200 字节。每帧一次性换上，不闪烁。
* **一位都不浪费。** 美术存储器宽 36 位，图形只用 32 位，剩下 4 位里放着脚本的常量。

## 数字

Vivado 2025.2 布局布线之后，器件 xc7a35ticsg324-1L。更多见[性能报告](docs/PERFORMANCE.zh.md)。

| | |
|---|---|
| 逻辑 | 20 800 个 LUT 用了 15 712（76%），触发器 11 387（27%），DSP 90 个用了 15 个 |
| 块 RAM | 50 个用了 48.5（97%）：美术 14，脚本 13，画面缓冲 8，地图 6，其余在各引擎里 |
| 时钟 | 80 MHz，余量 1.24 ns；同一份代码到 110 MHz 仍能收敛 |
| 功耗 | 0.39 W（估计） |
| 每秒模拟 30 次 | 最多 64 个带物理的实体，512 个粒子，384 只生物，15 360 格元胞，32 个线程 |
| 负载 | 最忙的一个 tick 只用掉 11% 的时间：这颗芯片能以九倍速度运行这个世界 |
| 这颗芯片的上限 | 改一个参数，粒子或生物可以加到 1 024 |
| 串口 | 2 Mbaud；有东西在动时每秒 20 到 30 帧 |

## 自己构建

```bash
python3 tools/build_assets.py && python3 tools/pinch.py game/main.pin --lang zh     # 美术和脚本 → mem/
sim/lint.sh && tb/run.sh                                                            # lint，自检测试台（Verilator）
sim/run.sh --lang zh -c "connect; ticks 90; key right 20; shot build/shots/a.png"   # 没有板子也能玩真正的 RTL
python3 sim/bots.py --lang zh                                                       # 机器人玩每个小游戏，走遍每扇门和每个地点，试剧情和菜单
vivado -mode batch -source vivado/build.tcl -tclargs tag=mine                       # 比特流和报告 → vivado/out/mine
```

时钟、粒子数、生物数和各个存储器的大小都是 [`vivado/build.tcl`](vivado/build.tcl) 的选项。

## 测过什么，没测过什么

* 每个模块都有自检测试台，多数与 Python 参考模型逐值比较。编译器对照指令集模拟器测试，指令集模拟器再对照 RTL。
* 机器人在仿真的芯片上玩通了所有小游戏、一直到结局的剧情、菜单和存档。仿真器像终端一样解码字节流，并与芯片内部的画面逐格比较。
* 已知：时间调成八倍（SW1）又很久没人管时，他可能把自己饿到 0。他只会不开心，不会死。
* **以上都在仿真里进行。** 真实的开发板和终端还没有系统地测过；如果在那里表现不一样，欢迎提 issue。

## 目录

| | |
|---|---|
| [`rtl/`](rtl) | SystemVerilog：处理器、引擎、画面、终端、输入、Flash、板级顶层 |
| [`game/`](game) | 游戏脚本；[谁管什么](docs/spec/SCRIPTS.md)，[语言](docs/spec/PINCH.md) |
| [`assets/`](assets) | 全部图片和地图，用 Python 画成 |
| [`tools/`](tools) | 编译器、指令集模拟器、美术和寄存器生成器、`play.py` |
| [`tb/`](tb)、[`sim/`](sim) | 测试台和参考模型；整机仿真（[怎么用](docs/spec/SIMULATION.md)） |
| [`vivado/`](vivado)、[`constraints/`](constraints) | 构建、加载、烧写脚本，引脚 |
| [`docs/`](docs) | 架构、性能、指南；[硬件的精确行为](docs/spec/HARDWARE.md)，[寄存器](docs/spec/REGISTERS.md) |

## 致谢

Clawd 是 Anthropic 的角色。这是一个非官方、非商业的同人项目，与 Anthropic 没有关系，也没有得到其认可。

主角的姿势、表情和服装灵感来源于 **鹿鹿（[@rullerzhou-afk](https://github.com/rullerzhou-afk)）** 的 [Clawd on Desk](https://github.com/rullerzhou-afk/clawd-on-desk)。
原作的一切权利归原权利人所有，不得用于商业用途。其余内容都是为这个游戏制作的。详见 [`NOTICE.md`](NOTICE.md)。
