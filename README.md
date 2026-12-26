# xiaohei | 小米 CR6608 编译教程

这是 GitHub Actions 源码项目，不是可直接刷入的固件。仅针对小米 Mi Router CR6608 标准 OpenWrt 布局。不要用于 CR6606、CR6609 或未确认分区布局的设备。

## 第一次编译

1. 解压项目 ZIP，打开能直接看见 `packages.txt` 的目录。Windows 资源管理器中选择“查看 > 显示 > 隐藏的项目”，确认有 `.github` 目录。
2. 登录 GitHub，点右上角 `+ > New repository`，仓库名可填 `xiaohei-cr6608`。选择 **Private（私有）**，因为项目内含默认无线密码。注意私有仓库的 Actions 可用额度。
3. 在新仓库点击 `uploading an existing file` 或 `Add file > Upload files`。把解压目录里的所有文件和文件夹一起拖入，点 `Commit changes`。不要只上传 ZIP，也不要多套一层文件夹。
4. 在仓库首页确认能直接看到 `.github/workflows/build.yml`、`files/`、`local/`、`scripts/`、`packages.txt`。如果网页漏掉隐藏目录，用 GitHub Desktop 克隆仓库，将解压内容放入仓库根目录，提交并推送。
5. 点 `Actions > Build xiaohei CR6608 > Run workflow`，选择默认分支，再点绿色 `Run workflow`。已经固定机型，不需要填写参数。
6. 打开运行记录。显示绿色对勾后，在页面底部 `Artifacts` 下载 `xiaohei-25.12.7-CR6608` 并解压。红叉表示失败，展开第一个报错步骤查看原因。

## 固件和首次连接

- 先备份配置，确认有恢复方式。只有已运行兼容 OpenWrt、分区布局一致且升级校验通过的 CR6608，才考虑使用 `xiaomi_mi-router-cr6608-squashfs-sysupgrade.bin` 结尾的文件。不要强制跳过校验。首次使用这套默认值建议不保留旧配置，会清除原有设置。
- 小米原厂系统不要直接上传这些文件。`firmware.bin` 不是小米原厂网页升级包，`initramfs-kernel.bin` 是临时启动镜像。第三方引导或改分区的设备需另外确认刷写方法。
- 用网线接 LAN 口，电脑设为自动获取地址，打开 `http://192.168.3.1`。管理账号 `root`，项目没有设置管理密码，首次登录立即设置。双频 WiFi 名 `xiaohei`，初始密码 `123456aaa`，请尽快更换并按所在地设置无线国家代码。
- 主机名和 LuCI 概览显示型号均为 `xiaohei`，底层仍为 `xiaomi,mi-router-cr6608`。默认简体中文、Vantage 主题。定时重启在“系统 > 定时重启”，默认关闭。先核对时区和时间，启用后每天按路由器时间执行，开机前十分钟跳过。该插件是项目自带的同名实现，不是第三方原包。
- PassWall 使用 Xray 核心，未预设节点。使用前自行配置。可在编译产物的 `.manifest` 中查看实际装入的包。

## 以后只改 packages.txt 添加插件

在仓库点 `packages.txt`，点铅笔，每行添加一个包名，提交后重新运行 Actions。例如：

```text
luci-app-sqm
ai:luci-app-ttyd
```

优先使用项目锁定的 openwrt.ai 缓存。其他普通包名优先从源码编译，源码没有才查 openwrt.ai。`ai:` 指定使用该站软件包。`#` 后为注释。不要填下载地址或版本。开启 LuCI 简体中文选项，并扫描可用的 `luci-i18n-*-zh-cn` 包；没有单独翻译的插件可能仍显示英文。添加插件不需要改工作流。

## 软件源与校验

项目固定 OpenWrt `v25.12.7`、`ramips/mt7621`、`xiaomi_mi-router-cr6608`，使用官方发布对应的 feeds。检查源码内核 `6.12.122`，不强改版本号。内核编译用户为 `395392372`，编译主机为 `xiaohei`。可查看产物 `compile.h`，开机后执行 `uname -r` 和 `cat /proc/version` 核对 `395392372@xiaohei`。这是构建标识，不是防复制授权机制，不修改或挂载覆盖 `/proc/version`。

第三方来源：https://dl.openwrt.ai/packages-25.12/mipsel_24kc/kiddin9/

项目使用 OPKG。`ai-cache/` 内含从上述目录下载的 13 个 IPK，包括 PassWall、Xray、Vantage 和相关依赖。上传时请保留整个目录。默认配置不需要实时访问该站，但仍需联网下载官方源码等。每次编译核对 `index.json` 中的 SHA256，不匹配就停止。缓存不会随上游自动升级；更新时要同时更新 IPK 和来自上游 Packages.gz 的对应散列。PassWall 和 Vantage 包已内置中文翻译。

新增未缓存的第三方包时才在线查询 Packages.gz；无索引时通过 HTTPS 目录读取包，只有下载后记录的散列，不代表独立签名认证。仅在信任该来源时运行。`sources.json` 记录实际文件名和散列。

这里使用的是编译时软件源，不是刷机后可直接更新的在线 OPKG 仓库。官方 25.12 默认使用 APK，不能混装。项目未配置第三方运行时签名密钥，不要关闭签名校验或从其他内核版本安装驱动。加包请重新编译。

## 排错

- `403`、`520` 或 `Unavailable package`：查看 `Not cached or in source` 后的包名，检查是否新增了未缓存的第三方包。`Missing pinned IPK` 表示缓存文件未完整上传。
- 此版本跳过五个未使用且存在循环依赖的 feed 配方：dnsdist（含 full）、luci-app-weechat、snort3、knot-resolver、openappid。如需这些包，须先处理对应配方的依赖问题。
- `Not selectable` 或依赖冲突：检查刚加的插件及软件源版本。不要强制忽略依赖。第三方包与官方源码的兼容性以实际编译、上机测试为准。
- `No unique sysupgrade image`：查日志中是否提示镜像过大，先减少额外插件。下载后可用 Windows PowerShell 的 `Get-FileHash 文件名.bin` 与 `sha256sums` 对照。
