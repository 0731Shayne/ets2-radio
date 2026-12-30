# 欧卡电台 · ETS2 Radio

> **本项目内置的 100 个频道均不使用蜻蜓 FM 直播源。** 早期测试时，部分蜻蜓 FM 电台在《欧卡 2》里播放几秒后就会卡住，因此我们选用了[央广网](https://www.cnr.cn/)和[国际在线](https://www.cri.cn/)的公开直播源。

在《欧洲卡车模拟 2》里听新闻、交通和英语广播。保留已有电台和收藏。Mac 版和 Windows 图形版提供自动启动选项，Windows 也可直接运行源码。

**[Windows 终端版 · 无打包 EXE](https://github.com/0731Shayne/ets2-radio/releases/latest/download/ets2-radio-windows-cli.zip)** · **[Windows 图形版 · x64](https://github.com/0731Shayne/ets2-radio/releases/latest/download/ets2-radio-windows-x64.zip)** · **[Mac / CrossOver 下载](https://github.com/0731Shayne/ets2-radio/releases/latest/download/ets2-radio-mac.zip)** · [所有版本](https://github.com/0731Shayne/ets2-radio/releases)

> **在 Mac 上用 CrossOver 玩 Windows 版欧卡？** 下载 Mac 包。三个包任选其一，都使用相同的 100 个频道与本机端口。

## 从 1.1.0 升级

退出游戏并停止旧版电台，解压新版。重新运行新版的安装功能即可补齐所缺频道，已有的频道和收藏状态会保留。原有 38 个内置频道都在时，本次增加 62 个。

- Windows 图形版点击 **安装 / 更新频道**。若更换了解压目录，请重新设置随登录启动的快捷方式。
- Windows 终端版运行新版 `install.cmd`，之后用新版 `radio.cmd` 收听。
- Mac 版运行新版 **安装电台.command**。已经使用按需启动的玩家还要运行新版 **启用按需启动.command**，让后台加载新频道。

## 首次使用

先在游戏中打开收音机。如果没有电台清单，先让游戏生成清单，再正常退出游戏。解压对应系统的 ZIP，保留整个文件夹。

### Windows 终端版

**无需下载 ETS2Radio.exe**。此包只有 Python 源码、可选的 Windows 命令文件和说明。需要已安装 Python 3.11+、带 libmp3lame 的 FFmpeg 和 Windows 自带的 curl。请确保能在终端使用 `python` 和 `ffmpeg`。Python 和 FFmpeg 本身是系统上独立安装的程序。

1. 退出游戏，解压到普通文件夹，双击 `install.cmd`。这一步只需做一次。
2. 双击 `radio.cmd`，保持终端窗口开启，进入收音机选台。停止收听后，在该窗口按 **Ctrl + C**。
3. 如需恢复列表，先关闭游戏和电台，再双击 `restore.cmd`。此版本不配置登录启动。

也可以完全不用命令文件，在解压目录打开 PowerShell 或 Windows 终端，分行运行以下命令。若系统使用 Python 启动器，可将 `python` 换成 `py -3`。

```powershell
python radio.py --check
python radio.py --install
python radio.py
```

如文档目录不在默认位置，可以在安装时手动指定清单。以下示例路径需要换成你的实际路径。

```powershell
python radio.py --install --target "D:\Games\Euro Truck Simulator 2\live_streams.sii"
```

使用 `python radio.py --list` 查看台名，使用 `python radio.py --restore` 恢复自动备份。自定义路径的用户在恢复时也要加上相同的 `--target` 参数。

### Windows 图形版（Windows 10 / 11 x64）

1. 将解压目录放到固定位置，打开 **ETS2Radio.exe**。发布包包含 Python 运行环境，无需另外安装 Python。程序未签名，运行前可在发布页校验下载包。
2. 如果提示缺少 FFmpeg，可点 **安装 FFmpeg**，确认后通过 WinGet 安装 `Gyan.FFmpeg`。也可从 [FFmpeg 下载页](https://ffmpeg.org/download.html)选择带 MP3 编码器的 Windows 构建，将 `ffmpeg.exe` 放在 `ETS2Radio.exe` 旁，重新打开应用。FFmpeg 未打包分发。
3. 检查清单路径，点 **安装 / 更新频道**。安装后电台会自动启动。若提示找不到清单，可自行选择游戏实际使用的 `live_streams.sii`。
4. 希望以后直接选台，勾选 **随 Windows 登录启动电台并最小化**。这是可选项，只在当前用户的启动文件夹添加快捷方式，取消勾选即可移除。若移动或删除程序，请先取消勾选。
5. 保持窗口最小化即可游戏。关闭窗口会停止本次服务。未开启随登录启动时，下次打开程序后点 **启动电台**。

### macOS / CrossOver

需要 Python 3.11 或更新版本和带 `libmp3lame` 的 FFmpeg。已安装 [Homebrew](https://brew.sh/) 的用户可运行 `brew install python ffmpeg`。

1. 双击 **安装电台.command**。如果找到两份清单，按提示选 CrossOver 或原生 Mac。已使用旧版的玩家可以跳过这一步。
2. 选一种方式收听。
   - **按需启动**　先关闭手动版，再运行一次 **启用按需启动.command**。脚本会安装当前用户的 LaunchAgent，并检查本机端口。之后可以关闭终端。系统保留本机端口，收到播放器请求后唤醒转码工具。所有连接断开约 45 秒后工具退出，下一次请求会再唤醒它。
   - **手动启动**　运行 **欧卡电台稳定版.command**，保持终端打开，结束时按 **Control + C**。
3. 运行 **停用按需启动.command** 可移除本工具安装的 LaunchAgent 和后台脚本，保留游戏电台清单。安装新版本或更换 Python、FFmpeg 位置后，可再次运行启用脚本。

Mac 按需启动只使用当前用户的 `~/Library/LaunchAgents/io.github.0731shayne.ets2-radio.plist` 和 `~/Library/Application Support/ETS2Radio/radio.py`。若系统提示后台项目，请核对名称和路径。文件为未签名脚本，运行前可查看源码。请勿单独移动启动器，需保留同目录的 Python 文件。

## 在游戏里收听

打开游戏收音机的收藏列表，选名称带「本地」的频道，等待缓冲。首次安装后，正常收听不需要打开模组管理器。

**为什么不做成 .scs？** 普通模组通过[游戏的模组管理器](https://modding.scssoft.com/wiki/Documentation/Engine/Mod_manager)挂载资源。本工具需要在播放器和网络直播之间做实时转码、缓冲和断流重试，单靠挂载资源无法启动这套程序。工具不往游戏里注入 DLL，也不占用模组加载顺序。

## 100 个频道

| 类别 | 频道 |
| --- | --- |
| 全国及区域（11） | 中国之声、中国交通广播、经济之声、环球资讯广播、台海之声、神州之声、大湾区之声、香港之声、中国乡村之声、南海之声、老年之声 |
| 英语（1） | CGTN Radio 英语 |
| 交通与驾车（24） | 广东羊城交通广播、深圳交通频率、江苏交通广播、浙江交通之声、山东交通广播、河北交通广播、四川交通广播、陕西交通广播、福建交通广播、安徽交通广播、辽宁交通广播、广西交通广播、海南交通广播、云南交通广播、内蒙古交通之声广播、吉林交通广播、黑龙江私家车频道广播、黑龙江交通广播、江西交通广播、深圳私家车广播、西藏对外交通广播、甘肃交通广播、新疆交通广播、新疆私家车广播 |
| 地方新闻与综合（31） | 北京新闻广播、北京京津冀之声、上海新闻广播、广东新闻广播、湖南新闻频道、江苏新闻广播、浙江之声、重庆新闻广播、陕西新闻广播、河南新闻广播、福建新闻广播、湖北之声、河北综合广播、山西综合广播、内蒙古新闻综合广播、辽宁综合广播、吉林新闻综合广播、延边新闻广播、黑龙江新闻广播、江苏新闻综合广播、安徽新闻广播、江西新闻广播、海南新闻广播、四川综合广播、贵州综合广播、云南新闻广播、甘肃新闻综合广播、青海新闻综合广播 青海之声、宁夏新闻广播、新疆新闻广播、新疆兵团综合广播 |
| 财经（17） | 河北经济广播、辽宁经济广播、吉林经济广播、江苏财经广播、浙江经济广播、安徽经济广播、福建经济电台961、山东经济广播、河南经济广播、湖北经济广播、广东珠江经济台、广西经济广播、重庆经济广播、贵州经济广播、云南经济广播、陕西经济广播、青海广播电视台经济广播 |
| 城市与生活（16） | 河北生活广播、江苏金陵之声、浙江城市之声、安徽生活广播、福建都市广播、湖南电台潇湘之声、广东城市之声、广东南粤之声、广东南方生活广播、广西教育生活广播、重庆都市广播、贵州都市广播、西藏都市生活广播、甘肃都市调频、甘肃黄河之声、上海东方广播电台 |

频道可能因地区、网络、节目时段或上游地址变化而暂时不可用。请遵守来源平台的使用条款。项目仅提供本机收听工具，未附广播录音，与游戏和电台运营方无隶属关系。

## 工作原理

游戏访问 `127.0.0.1:18763`。选台后，脚本按连接启动 FFmpeg，将该台的直播转成 128 kbps、48 kHz 双声道 MP3。切台时新旧连接可能短暂重叠。待机期间不持续转码，也不同时连接全部电台。

- 只监听本机回环地址。不会安装常驻服务，不记录节目，不上传游戏文件。直播服务商会收到正常的网络请求。
- 目标起播缓冲约为 12 秒的音频，实际等待取决于网速和分片。断流时自动重试，缓冲耗尽后暂时发出静音，网络恢复后重新缓冲。
- 名称里的「本地」指本机转码，收听仍需联网。部分频道会在选台时从官方目录取得当前播放地址。请勿分享含临时参数的链接。

## 清单位置与恢复

| 目标 | 电台文件 |
| --- | --- |
| Windows | 系统“文档”目录下的 `Euro Truck Simulator 2/live_streams.sii`，包括已重定向的目录 |
| `crossover` | `~/Documents/Euro Truck Simulator 2/live_streams.sii` |
| `mac` | `~/Library/Application Support/Euro Truck Simulator 2/live_streams.sii` |

若容器未映射到 Mac 的文稿目录，请指定实际使用的 `live_streams.sii`。Windows 图形版使用“选择文件”按钮。下面各行是 Mac 版可单独使用的示例。

```sh
/bin/sh ./安装电台.command --target crossover
/bin/sh ./安装电台.command --target mac
/bin/sh ./安装电台.command --target "/完整路径/Euro Truck Simulator 2/live_streams.sii"
/bin/sh ./恢复电台.command --target crossover
```

重复安装会跳过相同的本机频道地址。若游戏更新电台列表后频道消失，退出游戏并再次运行安装器。程序只处理电台清单，不修改游戏存档、模组和画质设置。

Windows 的“恢复备份”和 Mac 的 **恢复电台.command** 都用同目录的 `live_streams.sii.ets2-radio.bak` 恢复上次实际添加频道前的清单。如果安装后改过收藏、游戏重写了清单或新增了其他电台，自动恢复可能会停止。请先另存当前清单，再与备份比对，避免丢失改动。更早的备份可能带有额外的文件名后缀。

## 常见问题

- **提示端口占用**　每台电脑只开一个播放器。Mac 按需启动模式会由系统保留端口，先停用它才能打开手动版。
- **有电台但没有声音**　手动版先确认窗口显示「电台已就绪」。Mac 按需模式可重新运行启用脚本检查本地服务。如果持续重试，先换台，检查本机网络或电台的官方播放器。
- **看不到新台**　确认使用了正确的清单，并清除游戏里的语言或类别筛选。Mac 手动版可运行 `/bin/sh ./欧卡电台稳定版.command --list` 查看内置频道。
- **反馈问题**　请提供台名、系统版本和终端里不含个人信息的报错。无需上传整份游戏清单、存档或直播链接。

## 开发与验证

从源码仓库运行 `python3 -B -m unittest -v test_radio.py`。测试使用模拟电台和临时清单，覆盖重复安装、收藏保护、备份恢复、断流静音和按需转码。`--check` 只在本机检查 MP3 编码器并报告频道数。两种检查都不能替代实际网络和游戏内的收听测试。


Windows 源码入口是 `windows_app.py`，使用带 Tk 的 Python 3.11+。先安装 `python -m pip install pyinstaller==6.16.0 pywin32==311`，再运行 `python -m PyInstaller --windowed --onedir --noupx --name ETS2Radio windows_app.py`。登录启动选项仅在打包版中启用。仓库的手动构建流程使用 GitHub 托管的 Windows 和 macOS 运行器，测试期间只使用本地模拟音频，不录制节目。
