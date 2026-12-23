# 上板与游玩指南

从插上 USB 线到开始玩，再到断电也能自己启动。所有命令都在项目根目录里执行。

## 0. 准备

| 需要 | 说明 |
|---|---|
| Digilent Arty A7-35T | 只用板子本身和一根 Micro-USB 线，不接任何外设 |
| `release/clawd_os_zh.bit` | 已经综合、布局布线好的比特流（中文版）；英文版是 `clawd_os_en.bit` |
| [openFPGALoader](https://github.com/trabucayre/openFPGALoader) | `brew install openfpgaloader`；也可以用 Vivado，见第 5 节 |
| kitty 终端，Python 3 | `tools/play.py` 只用标准库 |

加载比特流的程序和终端都要用到板子上同一颗 USB 芯片，但它有两个通道：加载走 A 通道，串口走 B 通道，互不影响。
唯一的例外：别的程序正占着加载通道时（例如 `run_vivado.sh` 打开的 `openFPGALoader --xvc` 窗口），要先把它关掉。

## 1. 先临时加载（断电就忘，不写 Flash）

```bash
openFPGALoader -b arty_a7_35t release/clawd_os_zh.bit
```

加载完成后绿色的 DONE 灯亮，世界马上开始运行，不需要打开终端：

* **LD4** 开始心跳（这是他活着的标志）；
* 四盏彩灯依次是天空、心情、他正在做的事、天气。

如果彩灯太亮或太暗：菜单 → 设置里可以调。

## 2. 打开终端

```bash
python3 tools/play.py --window
```

它会打开一个 160×50 格的 kitty 窗口，自动找到串口，敲几下回车让板子识别波特率（默认 2 Mbaud），然后画面就出来了。
**Ctrl-Q 离开**；世界不会停，下次连上会告诉你离开了多久。

窗口装不下时把字调小（Cmd 和 −），或者 `--size 7`。不想用这个脚本，任何“原始模式”的串口终端都行，例如：

```bash
tio -b 2000000 /dev/cu.usbserial-*1
```

然后按一下回车。`play.py` 只搬运字节，不参与画面和游戏；它比普通终端多做的一件事是：窗口跟不上时让板子等一等。

### 录屏：让它自己演一遍

```bash
python3 tools/present.py --window
```

`present.py` 和 `play.py` 一样连上板子，只是按键由它来按：带小克走过房间、工作室、实验室、厨房、花园、商店、矿洞和河边，写代码、换衣服，六个小游戏各玩一局，最后回到标题画面。
它看到的和你看到的一样多，世界、规则和画面仍然全部来自板子；只有画面下方的两行字幕是脚本写的（不想要就加 `--no-captions`）。

1. 先离开 `play.py`：串口一次只能给一个程序用。
2. 运行上面的命令，等窗口里出现“准备好了”。如果世界里正是夜里，它会先让小克睡到天亮。
3. 打开录屏（Cmd + Shift + 5，选中这个窗口），按空格开始。

| 按键 | 作用 |
|---|---|
| 空格 | 暂停，再按一次继续 |
| N 或 → | 跳到下一幕 |
| Ctrl-Q | 离开，世界不会停 |

`--short` 只演精华，大约一半长。`--list` 列出全部场景，也可以只点几幕：

```bash
python3 tools/present.py --window runner sandbox shop
```

它不碰存档，也不会选“新的世界”。某一幕没演成会自动接着演下一幕，结束后在命令行里说明是哪一幕；线上的全部收发录在 `build/present.rec`，用 `python3 sim/show.py --replay build/present.rec` 可以查看经过。

## 3. 怎么玩

| 按键 | 作用 |
|---|---|
| ← → | 走，按住会跑；从木码头走进河里可以潜水，空格往上游 |
| 空格 / 回车 | 做右下角写着的事；没事可做时跳一下 |
| ↑ | 同上；游戏里是跳 |
| X / Esc | 返回，停下 |
| C | 学会魔法以后：选择法术 |
| Tab | 菜单：背包、关于他、邻居、布置家具、**存档**、设置、帮助、回到标题 |
| 鼠标 | 点他是摸他；他的眼睛会跟着指针 |

40 秒不碰键盘，他就自己过日子。先带他走走：左边是工作室（写代码赚钱、街机）和实验室（电路谜题、粒子沙盒），右边是厨房、花园、森林（商店和矿洞）和河边。

### 不开终端，只用开发板

板子从左到右是 `SW3 SW2 SW1 SW0`　`BTN3 BTN2 BTN1 BTN0`。

| 控件 | 他自己过日子时 | 由你控制时（SW0 拨上，或刚按过键盘） |
|---|---|---|
| BTN3 | 叫他过来 | 左 |
| BTN2 | 开关灯；按住换一套颜色 | 右 |
| BTN1 | 喂他 | 返回 |
| BTN0 | 摸他 | 做 |
| BTN2 + BTN1 | “螃蟹说”：看四盏彩灯记顺序，再用按键复述 | 在小游戏里：退出 |
| BTN3 + BTN0 按住 3 秒 | 存档（彩灯倒数） | 同左 |

| 开关 | 作用 |
|---|---|
| SW0 | 上：一直由你控制 |
| SW1 | 上：时间快八倍 |
| SW2 | 上：绿色掌机配色 |
| SW3 | 上：四盏彩灯变成天空颜色的小夜灯 |

小灯：**LD4** 心跳，**LD5** 饿了（呼吸 → 闪烁），**LD6** 困了，**LD7** 有新鲜事。

## 4. 断电也能自己启动（写入 Flash）

**这一步会覆盖板子 Flash 里原来的设计，由你自己决定要不要做。** 临时加载已经能玩全部内容，包括存档。

想保留 Flash 里现在的内容，先备份整块 16 MB（几分钟）：

```bash
openFPGALoader -b arty_a7_35t --dump-flash --file-size 16777216 arty_flash_backup.bin
```

写入并校验：

```bash
openFPGALoader -b arty_a7_35t -f --verify release/clawd_os_zh.bit
```

写完按一下板子上的 PROG 键，或拔插一次电源，约半秒后世界自己开始。确认 **JP1**（MODE）跳线插着，否则 FPGA 不会从 Flash 启动
（见 Digilent 的 [Arty A7 参考手册](https://digilent.com/reference/programmable-logic/arty-a7/reference-manual)）。

以后想恢复原来的内容：`openFPGALoader -b arty_a7_35t -f arty_flash_backup.bin`。

**存档在哪里。** 游戏存档用 Flash 的最后 512 KB，比特流在最前面约 1.7 MB，互不相干；重新烧写比特流不会碰到存档。
游戏里的硬件只能写最后那 512 KB，地址高位是焊死的常量。中文版和英文版共用同一批存档。以后换了新版本，如果存的内容变了，旧存档会被忽略，不会读出乱七八糟的东西。

## 5. 用 Vivado

自己综合（比特流已经给你了，这一步可选）。`vivado/sync.sh` 把需要的文件复制到 `~/Downloads/Vivado/ClawdOS`，不会动那里的任何其他东西，也不会动启动脚本和容器：

```bash
vivado/sync.sh
```

```bash
~/Downloads/Vivado/run_vivado.sh arty_a7_35t
```

注意要写上 `arty_a7_35t`，这个脚本默认的是 100T。进入容器里的命令行后：

```bash
cd ClawdOS && vivado -mode batch -source vivado/build.tcl
```

临时加载（经过你脚本里的 XVC）：

```bash
vivado -mode batch -source vivado/program.tcl
```

结果在 `vivado/out/<tag>/`，包括时序、资源、功耗报告；回到 Mac 上用 `vivado/sync.sh back` 取回。
`vivado/flash.tcl` 写 Flash，没有确认参数时只打印说明。规模可以调，见 `build.tcl` 开头，例如 `-tclargs clk=100` 或 `n_life=1024`。

想让另一台装有 Vivado 的机器来跑：`vivado/remote.sh tag=名字`，见文件开头。

## 6. 出了问题

| 现象 | 看这里 |
|---|---|
| `play.py` 说找不到板子 | 换一根能传数据的 USB 线；`ls /dev/cu.usbserial*` 应该有两个，串口是编号大的那个 |
| 说板子没有回答 | DONE 灯亮吗？LD4 在跳吗？都正常就加 `--baud 115200` 试试，再试 1000000 |
| 左上角写着“窗口太小” | 游戏要 160×50 格。把字调小（Cmd 和 −）或把窗口拉大，画面会自己重新对齐 |
| 画面卡顿 | 正常情况下走路约 20–30 帧，大画面变化时会少一些。用了 USB 集线器的话直接插电脑；窗口字号太小时 kitty 本身也要更多时间 |
| 颜色怪 | 菜单 → 设置 → 终端颜色，从“调色板”换成“直接”。kitty 不需要；给不支持改颜色表的终端用 |
| 一打开终端世界就重来 | 不应该发生：JP2 跳线会让串口拉低复位线，硬件会忽略这种情况。如果还是遇到，拔掉 **JP2** 就行 |
| 终端开着时 RESET 键没反应 | 同一个原因：JP2 插着时这根线被串口芯片占着。按一下再松开 RESET（不到 1.5 秒）才算数 |
| LD4 不跳 | 重新加载比特流；仍然不跳的话，看 `openFPGALoader` 有没有报错，把它的输出贴到 issue 里 |
| 存档失败 | 菜单会说“存储芯片没有回应”。游戏本身不受影响 |

## 7. 第一次上板的检查清单

仿真里都通过了，但下面几件事只有真实硬件才能证明：

1. DONE 灯亮以后 LD4 开始心跳，四盏彩灯有颜色；
2. 按住 BTN3 + BTN0 三秒，彩灯倒数，然后绿色流水，再按 RESET：世界应该接着存档继续；
3. 终端画面没有撕裂、错位和残影；
4. 开关和按钮的左右顺序与上面的表一致。
