# IPA 助手 · ipatool-gui-zh

在 Windows 上搜索 App Store、查看可用历史版本，把自己已获授权的 iPhone 和 iPad 应用保存成 IPA。也能离线浏览电脑里的 IPA 文件，按应用名、版本、文件名或 Bundle ID 筛选。

[下载 Windows x64 独立版 / Download EXE](https://github.com/snapclack/ipatool-gui-zh/releases/download/v1.1/IPAHelper-1.1-Windows-x64.exe) · [v1.1 发布说明与校验值](https://github.com/snapclack/ipatool-gui-zh/releases/tag/v1.1) · [上游 ipatool](https://github.com/majd/ipatool) · [MIT 许可证](LICENSE)

## 快速开始

**单文件版**　双击 `IPAHelper-1.1-Windows-x64.exe` 即可使用，内含 Python 运行环境和 ipatool 2.8.3，不需要安装 Python 或 iTunes。首次启动时可能需要几秒钟。请只运行可信来源的文件。

默认跟随 Windows 显示语言。中文系统显示简体中文，其他语言显示英文。左上角可切换「跟随系统」「简体中文」「English」，设置保存在 `%LOCALAPPDATA%\IPAHelper\language.txt`。登录指南和登录窗口说明会一起切换，ipatool 自身的英文输入提示保留原文，方便对照。

**English**　Run the standalone Windows x64 EXE. Choose System, 简体中文 or English in the top left. Open **Sign-in guide** before signing in. Create a separate local passphrase at the first `enter passphrase` prompt, then use it to unlock IPA Helper. After a download, use the green confirmation bar to locate the saved file.

## 从源码运行

1. 准备 Windows 10/11 x64 和 [Python 3.10 或更高版本](https://www.python.org/downloads/windows/)。推荐使用标准 64 位安装包，保留 Tcl/Tk 和 Python 启动器，或把 Python 加入 PATH。
2. 将源码 ZIP **全部解压**到可写目录，双击 `start.cmd`。无需管理员权限、iTunes 或额外的 pip 包。
3. 首次启动会从 [ipatool v2.8.3 官方发行页](https://github.com/majd/ipatool/releases/tag/v2.8.3) 下载 Windows x64 压缩包，并分别核对压缩包和程序的 SHA-256。之后使用本地副本。
4. 只想查找本地文件时，打开「本机 IPA」即可，无需登录。默认检查用户下载目录、下载目录下的 IPA 文件夹、iTunes 旧版应用目录以及本次选择的保存目录。

若网络受限，可手动下载 [官方压缩包](https://github.com/majd/ipatool/releases/download/v2.8.3/ipatool-2.8.3-windows-amd64.tar.gz)，保留原文件名放到 `start.cmd` 旁，再双击启动。校验不通过时程序会停止，请勿替换成来路不明的可执行文件。

## 下载指定版本

**登录** → **搜索应用** → **查看历史版本** → **下载所选版本**

- 在新开的 ipatool 窗口输入 Apple 账户、密码及按需出现的双重认证码。登录前请确保账户已在 App Store 完成设置。
- 首次看到 `enter passphrase` 时，创建独立的本地口令并妥善保存。下次看到「已保存账户 · 待解锁」，点击「解锁」输入同一口令即可。这里不需要 Apple 账户密码或验证码。
- 在商店页输入应用名或 App Store 数字 ID，选对 iPhone 或 iPad。双击应用查看历史版本。版本 ID 是商店内部编号，双击一行可以查看对应的版本号和日期。「查询更多版本号」会逐批读取，避免并发访问同一个凭据库。
- 选中目标版本并确认下载。默认保存在用户的 `Downloads\IPA` 文件夹。已有同名文件会保留。下载完成后会核对包内应用信息，不会自动购买或安装。
- 提示缺少授权时，请先在自己的设备上通过 App Store 正常获取应用。Apple 可能因地区、账户、设备兼容性或下架策略限制可下载的版本。能下载 IPA 不代表可以在任意设备上直接安装或降级。
- 下载并保存后，窗口下方的绿色提示会显示文件名和实际大小。点击「定位文件」可在资源管理器中选中文件。提示可手动关闭。

## 文件信息查询

打开「文件信息查询」，可查看 App Weight Watch 的包体积记录、七麦数据的版本对比、Apple App Store 的官方说明、iPa4Fun 的英文更新历史、DumpIPA 的版本 ID 和部分包大小。先在商店页选择应用，再切换查询地区，Apple 和七麦的链接会带上应用 ID。其余网站可按应用名搜索。

这些入口会在默认浏览器打开网页，收录范围和访问条件由各网站决定。部分七麦数据可能需要登录。请勿在第三方查询网站输入 Apple 密码、验证码或本地口令。网页显示的大小与下载的 IPA 可能不同，以实际文件为准。

## 安全与隐私

这是独立的第三方桌面项目，与 Apple 和 ipatool 作者没有从属关系。请仅使用自己有权访问的账户和应用，不要分发已购 IPA 或他人数据。

- 登录由上游 ipatool 在本机执行。它会与 Apple 通信，并在用户主目录的 `.ipatool` 下保存凭据和会话文件。请保护整个目录，不要将其上传到仓库或发给他人。
- 助手解锁期间会在进程内存中保留本地口令，通过子进程标准输入传递给专用会话。口令不放入命令行参数、不写入日志。点「锁定」或退出助手会释放引用，不能保证内存立即擦除。「退出登录」会调用 ipatool 清除保存的登录凭据，其他共用同一账户目录的 ipatool 客户端也会受影响。
- 诊断日志位于 `%LOCALAPPDATA%\IPAHelper\status.log`，只记录时间、操作类型及结果类别。反馈问题前请遮挡账户、个人路径、交易信息和验证码。不要贴出完整登录窗口。
- 若遇到 403、502、超时或认证异常，请稍后再试。避免反复登录或同时运行多个 ipatool 实例。历史版本列表依赖 Apple 的在线服务。

## 开发与验证

在项目目录打开 PowerShell，运行 `python -I -B -m unittest discover -s . -p "test_*.py" -v`。离线测试使用合成数据，不读取真实账户。日常使用从 `start.cmd` 进入。

| 文件 | 用途 |
| --- | --- |
| `launch.py` | 下载并验证固定版本的上游程序 |
| `assistant.pyw` | Tkinter 界面、版本查询、下载与本地检索 |
| `login.py` | 打开 ipatool 自带的交互式登录 |
| `session.py` | 为单次命令提供独立的 Windows 口令输入通道 |
| `guide.py` | Windows 语言识别、语言偏好和中英文登录步骤 |
| `console_entry.py`、`IPAHelper.spec` | 独立版控制台入口与打包配置 |

### 生成单文件 EXE

在 Windows x64 上使用带 Tk 的 Python 3.11。在源码目录执行以下 PowerShell 命令。构建会下载并校验上游程序，已有通过校验的副本时会直接使用。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install pyinstaller==6.22.3
.\.venv\Scripts\python.exe -I -B -c "import runpy,pathlib;runpy.run_path('launch.py')['install'](pathlib.Path.cwd())"
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm IPAHelper.spec
```

构建产物为 `dist\IPAHelper.exe`。仅分享单文件 EXE 或经过检查的源码包，不要打包整个运行目录、个人配置或测试目录。

## 许可

本项目按 [MIT](LICENSE) 发布。上游 [majd/ipatool](https://github.com/majd/ipatool) 的版权归原作者所有，参见 [上游许可证](LICENSE-ipatool.txt)。本仓库不含上游二进制文件、Apple 软件、账号资料或 IPA 安装包。
