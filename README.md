# xiaohei | 小米 CR6608 编译教程

这是 GitHub Actions 源码项目，不是可直接刷入的固件。仅针对小米 Mi Router CR6608 标准 OpenWrt 布局。不要用于 CR6606、CR6609 或未确认分区布局的设备。

## 第一次编译

1. 打开仓库 `Settings > Secrets and variables > Actions`，点击 `New repository secret`。
2. 新增 `WIFI_PASSWORD`，填入初始无线密码（8 至 63 个可打印 ASCII 字符）。不要使用日常重要密码。
3. 再新增 `ARCHIVE_PASSWORD`，填入独立的随机解压密码，至少 16 位，妥善保存。
4. 本仓库只提交密码占位符，固件本身含无线密码，请勿公开解密后的固件。仅运行信任的代码。
5. 点 `Actions > Build xiaohei CR6608 > Run workflow`，选择默认分支，再点绿色 `Run workflow`。已经固定机型，不需要填写参数。
6. 打开运行记录。显示绿色对勾后，在页面底部 `Artifacts` 下载 `xiaohei-25.12.7-CR6608`，解压后用 7-Zip 和 `ARCHIVE_PASSWORD` 打开 `firmware.7z`。红叉表示失败，展开第一个报错步骤查看原因。

## 固件和首次连接

- 先备份配置，确认有恢复方式。只有已运行兼容 OpenWrt、分区布局一致且升级校验通过的 CR6608，才考虑使用 `xiaomi_mi-router-cr6608-squashfs-sysupgrade.bin` 结尾的文件。不要强制跳过校验。首次使用这套默认值建议不保留旧配置，会清除原有设置。
- 小米原厂系统不要直接上传这些文件。`firmware.bin` 不是小米原厂网页升级包，`initramfs-kernel.bin` 是临时启动镜像。第三方引导或改分区的设备需另外确认刷写方法。
- 用网线接 LAN 口，电脑设为自动获取地址，打开 `http://192.168.3.1`。管理账号 `root`，项目没有设置管理密码，首次登录立即设置。双频 WiFi 名 `xiaohei`，初始密码取自 `WIFI_PASSWORD`，请尽快更换并按所在地设置无线国家代码。
- 主机名和 LuCI 概览显示型号均为 `xiaohei`，底层仍为 `xiaomi,mi-router-cr6608`。默认简体中文、Vantage 主题。定时重启在“系统 > 定时重启”，默认关闭。先核对时区和时间，启用后每天按路由器时间执行，开机前十分钟跳过。该插件是项目自带的同名实现，不是第三方原包。
- PassWall 使用 Xray 核心，未预设节点。使用前自行配置。可在编译产物的 `.manifest` 中查看实际装入的包。

## 以后只改 packages.txt 添加插件

在仓库点 `packages.txt`，点铅笔，每行添加一个包名，提交后重新运行 Actions。例如：

```text
luci-app-sqm
ai:luci-app-ttyd
```

普通包名优先从源码编译，源码没有才查 openwrt.ai。`ai:` 强制从该目录下载，添加前确认包存在。`#` 后为注释。不要填下载地址或版本。开启 LuCI 简体中文选项，并扫描可用的 `luci-i18n-*-zh-cn` 包；没有单独翻译的插件可能仍显示英文。添加插件不需要改工作流。

## 软件源与校验

项目固定 OpenWrt `v25.12.7`、`ramips/mt7621`、`xiaomi_mi-router-cr6608`，使用官方发布对应的 feeds。检查源码内核 `6.12.122`，不强改版本号。内核编译用户为 `395392372`，编译主机为 `xiaohei`。可查看产物 `compile.h`，开机后执行 `uname -r` 和 `cat /proc/version` 核对 `395392372@xiaohei`。这是构建标识，不是防复制授权机制，不修改或挂载覆盖 `/proc/version`。

第三方来源：https://dl.openwrt.ai/packages-25.12/mipsel_24kc/kiddin9/

PassWall、Xray 和 Vantage 在编译时从该目录取 IPK，切换为 OPKG 构建。优先读取 Packages.gz，有 SHA256 时比对；无索引时通过 HTTPS 目录读取包，只有下载后记录的散列，不代表独立签名认证。仅在信任该来源时运行。`sources.json` 记录实际文件名和散列。第三方源滚动更新，不能保证每次相同。

这里使用的是编译时软件源，不是刷机后可直接更新的在线 OPKG 仓库。官方 25.12 默认使用 APK，不能混装。项目未配置第三方运行时签名密钥，不要关闭签名校验或从其他内核版本安装驱动。加包请重新编译。

## 排错

- `403` 或 `Unavailable package`：检查上述目录能否访问、包名是否仍存在。索引失败后会尝试目录；两者都不可用就停止，不会默默删除 PassWall。
- `Not selectable` 或依赖冲突：检查刚加的插件及软件源版本。不要强制忽略依赖。第三方包与官方源码的兼容性以实际编译、上机测试为准。
- `No unique sysupgrade image`：查日志中是否提示镜像过大，先减少额外插件。下载后可用 Windows PowerShell 的 `Get-FileHash 文件名.bin` 与 `sha256sums` 对照。
