# IPA 助手

**简体中文** · [English ↓](#ipa-helper)

在 Windows 上搜索 App Store，查看历史版本，把已获授权的 iPhone 和 iPad 应用下载为 IPA 文件。也可以离线管理本机的 IPA，按应用名、版本、文件名或 Bundle ID 筛选。

**[下载 Windows x64 独立版（38.7 MiB）](https://github.com/snapclack/ipatool-gui-zh/releases/download/v1.1/IPAHelper-1.1-Windows-x64.exe)** · [v1.1 发布说明与 SHA-256 校验值](https://github.com/snapclack/ipatool-gui-zh/releases/tag/v1.1)

## 快速开始

1. 在 Windows 10 或 11 上双击 `IPAHelper-1.1-Windows-x64.exe`。程序内置 Python 和 ipatool 2.8.3，无需另装 Python 或 iTunes。首次启动可能需要几秒钟。
2. 界面默认跟随 Windows 显示语言。中文系统显示简体中文，其他系统显示英文。左上角可以手动切换语言，登录指南和登录窗口说明也会同步切换。
3. 只想查找已有文件时，打开「本机 IPA」即可，无需登录。助手会检查下载目录、其中的 IPA 文件夹、旧版 iTunes 应用目录和本次选择的保存目录。

## 登录与解锁

先在设备上完成 App Store 账户设置，再点击「登录 Apple 账户」。对照「登录指南」，在弹出的 ipatool 窗口中按提示输入，每步按回车确认。

| 窗口提示 | 应该输入什么 |
| --- | --- |
| `enter Apple ID` | 用于 App Store 的邮箱或手机号 |
| `enter password` | Apple 账户密码，输入时内容会隐藏 |
| `enter 2FA code` | 仅在提示时输入受信任设备收到的六位验证码 |
| `enter passphrase` | 首次使用时自己创建的本地口令，以后每次都用同一个 |

**第一次看到 `enter passphrase` 时，即使提示里写着 `unlock`，也要自己设置一个独立口令并妥善保存。** 请勿在这里输入 Apple 密码、Windows 密码或验证码。

登录完成后按回车返回助手。看到「已保存账户 · 待解锁」时，点击「解锁」并输入本地口令即可，无需重新登录。

## 下载指定版本

1. 在「商店下载」输入应用名、App Store 链接或数字 ID，选择 iPhone 或 iPad，点击「搜索应用」。
2. 双击目标应用打开「查看历史版本」。版本 ID 是商店内部编号。双击某一行可查询版本号和发布日期，也可以点击「查询更多版本号」分批查看。
3. 选择目标版本，点击「下载所选版本」并确认。只需当前版本时，点击「下载最新版」。
4. 文件默认保存在用户目录下的 `Downloads\IPA`，同名文件会保留。保存并核对包内信息后，底部绿色提示会显示文件名和实际大小。点击「定位文件」即可在资源管理器中选中它。

若提示缺少授权，请先在自己的设备上通过 App Store 获取应用。助手不会自动购买或安装。Apple 可能因地区、账户、设备兼容性或下架策略限制可用版本。下载成功也不保证能在目标设备上安装或降级。

## 查询更新历史和文件大小

打开「文件信息查询」可访问下列网站。先在商店页选中应用，再选择查询地区，Apple 和七麦的链接会自动带上应用 ID。其他网站可按名称搜索。

| 网站 | 适合查询的内容 |
| --- | --- |
| [App Weight Watch](https://www.appweight.watch/) | 已收录版本的大小变化、发布日期和最低 iOS 版本 |
| [七麦数据](https://www.qimai.cn/) | 不同地区的版本记录、更新日志和发布频率，部分内容需登录 |
| [Apple App Store](https://apps.apple.com/cn/) | 官方更新说明、系统要求和当前版本大小 |
| [iPa4Fun](https://www.ipa4fun.com/) | 旧版本记录和英文更新说明 |
| [DumpIPA](https://www.dumpipa.com/) | 版本 ID 和部分安装包大小 |

网页在默认浏览器中打开。各站收录范围不同，文件大小请以实际下载的 IPA 为准。请勿在第三方查询网站输入 Apple 密码、验证码或本地口令。

## 安全与隐私

这是独立的第三方桌面项目，与 Apple 和 ipatool 作者没有从属关系。请仅使用自己有权访问的账户和应用，不要分发已购 IPA 或他人数据。

- 登录由上游 ipatool 在本机执行。它会与 Apple 通信，并在用户主目录的 `.ipatool` 下保存凭据和会话文件。请保护整个目录，不要将其上传到仓库或发给他人。
- 助手解锁期间会在进程内存中保留本地口令，通过子进程标准输入传递给专用会话。口令不放入命令行参数、不写入日志。点「锁定」或退出助手会释放引用，不能保证内存立即擦除。「退出登录」会调用 ipatool 清除保存的登录凭据，其他共用同一账户目录的 ipatool 客户端也会受影响。
- 诊断日志位于 `%LOCALAPPDATA%\IPAHelper\status.log`，只记录时间、操作类型及结果类别。反馈问题前请遮挡账户、个人路径、交易信息和验证码。不要贴出完整登录窗口。
- 若遇到 403、502、超时或认证异常，请稍后再试。避免反复登录或同时运行多个 ipatool 实例。历史版本列表依赖 Apple 的在线服务。
- 语言偏好保存在 `%LOCALAPPDATA%\IPAHelper\language.txt`。独立版未进行数字签名，Windows 可能显示提示。请从本仓库的发布页下载并核对校验值。

## 从源码运行

1. 准备 Windows 10/11 x64 和 [Python 3.10 或更高版本](https://www.python.org/downloads/windows/)。推荐使用标准 64 位安装包，保留 Tcl/Tk 和 Python 启动器，或把 Python 加入 PATH。
2. 将源码 ZIP **全部解压**到可写目录，双击 `start.cmd`。无需管理员权限、iTunes 或额外的 pip 包。
3. 首次启动会从 [ipatool v2.8.3 官方发行页](https://github.com/majd/ipatool/releases/tag/v2.8.3) 下载 Windows x64 压缩包，并分别核对压缩包和程序的 SHA-256。之后使用本地副本。

若网络受限，可手动下载 [官方压缩包](https://github.com/majd/ipatool/releases/download/v2.8.3/ipatool-2.8.3-windows-amd64.tar.gz)，保留原文件名放到 `start.cmd` 旁，再双击启动。校验不通过时程序会停止，请勿替换成来路不明的可执行文件。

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

---

# IPA Helper

[简体中文 ↑](#ipa-助手) · **English**

Search the App Store on Windows, browse previous releases, and save iPhone and iPad apps you’re licensed to use as IPA files. You can also browse local IPAs offline and filter them by app name, version, filename, or bundle ID.

**[Download for Windows x64 (38.7 MiB)](https://github.com/snapclack/ipatool-gui-zh/releases/download/v1.1/IPAHelper-1.1-Windows-x64.exe)** · [v1.1 release notes and SHA-256 checksum](https://github.com/snapclack/ipatool-gui-zh/releases/tag/v1.1)

## Quick start

1. On Windows 10 or 11, run `IPAHelper-1.1-Windows-x64.exe`. It includes Python and ipatool 2.8.3. You don’t need to install Python or iTunes separately. The first launch may take a few seconds.
2. The app follows your Windows display language by default. It uses Simplified Chinese on Chinese-language systems and English elsewhere. Use the menu in the upper left to change the language of the interface, sign-in guide, and console instructions together.
3. To browse files without signing in, open **Local IPAs**. IPA Helper checks your Downloads folder, its IPA subfolder, the legacy iTunes applications folder, and the destination you selected for this session.

## Sign in and unlock

Set up your App Store account on your device first. Click **Sign in to Apple** and follow the **Sign-in guide**. Enter each answer in the ipatool window and press Enter.

| Prompt | What to enter |
| --- | --- |
| `enter Apple ID` | The email address or phone number you use for the App Store |
| `enter password` | Your Apple Account password. The input is hidden. |
| `enter 2FA code` | The six-digit code from your trusted device, only when prompted |
| `enter passphrase` | A local passphrase you create the first time and reuse later |

**The first time you see `enter passphrase`, create a separate passphrase and store it safely, even if the prompt says `unlock`.** Never enter your Apple password, Windows password, or verification code here.

Once sign-in finishes, press Enter to return to IPA Helper. When you see **Saved · Locked**, click **Unlock** and enter your local passphrase. You can skip signing in again.

## Download a specific version

1. In **App Store**, enter an app name, App Store link, or numeric app ID. Choose iPhone or iPad and click **Search**.
2. Double-click an app to open **Version history**. A version ID is an internal store identifier. Double-click a row to look up its version number and release date, or click **Load more** to look up a batch.
3. Choose a version, click **Download selected**, and confirm. For the current version, click **Get latest**.
4. Files go to `Downloads\IPA` under your user profile by default. Existing files with the same name are preserved. Once the app saves the package and checks its metadata, a green bar shows the filename and actual size. Click **Show file** to select it in File Explorer.

If a license is missing, get the app from the App Store on your device first. IPA Helper never buys or installs apps automatically. Apple may limit availability by region, account, device compatibility, or delisting. A successful download doesn’t guarantee that you can install or downgrade the app on your device.

## Look up release history and file sizes

Open **App & file info** to visit the sites below. Select an app in the store tab and choose a region to open its listing on Apple or Qimai. Search by app name on the other sites.

| Website | What you can check |
| --- | --- |
| [App Weight Watch](https://www.appweight.watch/) | Size changes, release dates, and minimum iOS versions for tracked releases |
| [Qimai](https://www.qimai.cn/) | Regional version history, release notes, and update frequency. Some data requires a site account. |
| [Apple App Store](https://apps.apple.com/us/) | Official release notes, system requirements, and current app size |
| [iPa4Fun](https://www.ipa4fun.com/) | Archived versions and English release notes |
| [DumpIPA](https://www.dumpipa.com/) | Version IDs and some package sizes |

Links open in your default browser. Coverage varies, and the downloaded IPA may differ in size from a website’s estimate. Never enter your Apple password, verification code, or local passphrase on third-party lookup sites.

## Security and privacy

IPA Helper is an independent project with no affiliation to Apple or the ipatool authors. Use only accounts and apps you’re authorized to access. Don’t redistribute purchased IPAs or other people’s data.

- ipatool runs locally, communicates with Apple, and stores credentials and session files in `.ipatool` under your user profile. Keep that folder private.
- While unlocked, IPA Helper keeps the local passphrase in memory and sends it to a dedicated child process through standard input. It stays out of command-line arguments and logs. Locking or quitting releases the reference but cannot guarantee immediate memory erasure. **Sign out** clears saved ipatool credentials and affects other clients sharing that folder.
- The diagnostic log at `%LOCALAPPDATA%\IPAHelper\status.log` records timestamps, operation types, and result categories. Redact account details, paths, transactions, and verification codes when reporting issues. Never share the full sign-in window.
- If you encounter HTTP 403, HTTP 502, timeouts, or authentication errors, try again later. Avoid repeated sign-ins and simultaneous ipatool sessions. Version history depends on Apple’s online services.
- Your language preference is stored in `%LOCALAPPDATA%\IPAHelper\language.txt`. The standalone EXE is unsigned, so Windows may display a warning. Download it from this repository’s release page and verify the checksum.

## Run from source

1. Use Windows 10 or 11 x64 and [Python 3.10 or later](https://www.python.org/downloads/windows/). Install the standard 64-bit distribution with Tcl/Tk and the Python launcher, or add Python to PATH.
2. Extract the entire source ZIP to a writable folder and double-click `start.cmd`. You don’t need administrator privileges, iTunes, or extra pip packages.
3. On first launch, the app downloads the Windows x64 archive from the [official ipatool 2.8.3 release](https://github.com/majd/ipatool/releases/tag/v2.8.3) and verifies the SHA-256 checksums of both the archive and the executable. Later launches reuse the local copy.

If your network blocks the download, save the [official archive](https://github.com/majd/ipatool/releases/download/v2.8.3/ipatool-2.8.3-windows-amd64.tar.gz) next to `start.cmd` without renaming it, then try again. If verification fails, the launcher stops. Use only a trusted copy.

## Development and testing

Run `python -I -B -m unittest discover -s . -p "test_*.py" -v` from the project directory in PowerShell. The offline tests use synthetic data and don’t access a real account. For normal use, launch the source version with `start.cmd`.

| File | Purpose |
| --- | --- |
| `launch.py` | Download and verify the pinned ipatool version |
| `assistant.pyw` | Display the Tkinter interface, look up versions, download apps, and search local files |
| `login.py` | Start the interactive ipatool sign-in process |
| `session.py` | Provide an isolated Windows passphrase input channel for each command |
| `guide.py` | Detect the Windows language, save preferences, and provide bilingual sign-in instructions |
| `console_entry.py`, `IPAHelper.spec` | Provide the console entry point and build configuration for the standalone app |

### Build the standalone EXE

On Windows x64, use Python 3.11 with Tk. Run these commands in PowerShell from the source directory. The build downloads and verifies ipatool or reuses an existing verified copy.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install pyinstaller==6.22.3
.\.venv\Scripts\python.exe -I -B -c "import runpy,pathlib;runpy.run_path('launch.py')['install'](pathlib.Path.cwd())"
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm IPAHelper.spec
```

The output is `dist\IPAHelper.exe`. Distribute only the standalone EXE or a reviewed source archive. Keep personal settings, working directories, and test data out of shared packages.

## License

IPA Helper is released under the [MIT License](LICENSE). [majd/ipatool](https://github.com/majd/ipatool) belongs to its authors and is covered by its [upstream license](LICENSE-ipatool.txt). The source repository contains no upstream binaries, Apple software, account data, or IPA files.
