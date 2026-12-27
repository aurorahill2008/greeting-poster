# Greeting Poster｜专属祝福海报生成器

提供参考图、名单和祝福语，AI 即可批量制作专属祝福海报。微信扫码即可查看互动贺卡。

## 功能特色

- **自由设计**：根据参考图生成网页、动画和海报。
- **批量定制**：支持名单分组，按人设置称呼，按组匹配祝福语。
- **扫码部署**：无需自建服务器，微信扫码即可完成。
- **自动验码**：检查海报压缩后的二维码识别效果。

## 使用方法

1. 安装 Skill，提供参考图、名单和祝福语。
2. 预览效果，调整并确认定稿。
3. 微信扫码绑定花生壳 Drop，测试样例。
4. 获取分类整理好的海报、二维码及分发清单。

![示例海报与手机贺卡](examples/preview.jpg)

示例使用虚构数据。图中二维码指向保留的 .invalid 域名，无法联网。页面设计可随参考图变化。

## 贺卡声音

制作时先选「音乐和音效都要」「只保留音效」「只保留音乐」「都不要」。仅包含音乐时再选「AI 生成音乐」或「自己上传音乐」。音乐由助手调用可用的生成工具或由用户提供。静态海报不播放声音。

可选的本地脚本将已有音频嵌入无声模板。以下命令在不同的新设计目录中分别使用，输出文件必须尚不存在。同目录还需放置 poster.html，再按下方流程校验和预览。

~~~powershell
& $py scripts/sound.py examples/card.html design/card.html both --source generated --music track.mp3 --effect open.wav
& $py scripts/sound.py examples/card.html design/card.html effects --effect open.wav
& $py scripts/sound.py examples/card.html design/card.html music --source uploaded --music track.mp3
& $py scripts/sound.py examples/card.html design/card.html silent
~~~

脚本只打包音频，不联网、不生成音乐。支持 MP3、WAV、M4A、AAC、OGG，实际解码取决于浏览器。请使用可公开分发且已检查元数据的短音频，优先 MP3。开信按钮 #open 触发循环音乐和一次性音效，#again 返回封面。都不要时直接沿用无声模板，不会移除模板自带的声音。请用手机检查播放与静音。网页体积会增加，音频可被提取。

## 安装

下载 ZIP 并解压，将含 SKILL.md 的 greeting-poster 文件夹放到 Codex 用户目录 ~/.codex/skills/ 下，重启或重新加载技能。也可以直接让支持看图、编写 HTML 和运行本地脚本的助手读取 SKILL.md。仅下载代码不会自动运行 AI。

Windows PowerShell 示例，在项目根目录运行。推荐 Python 3.11–3.13。虚拟环境用于隔离运行依赖。Pillow 处理图片，Segno 生成二维码，zxing-cpp 验码，Playwright 调用浏览器，openpyxl 支持 Excel。

~~~powershell
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
# 已有 Edge 或 Chrome 可跳过下一行
& $py -m playwright install chromium
~~~

向助手发送示例请求并附上自己的参考图。

> 使用 $greeting-poster 做毕业贺卡。名单和祝福见附件，按分类使用原文。先让我看网页和海报预览。

## 离线试跑

~~~powershell
& $py scripts/validate.py examples/people.csv examples/wishes.json examples runs/demo
& $py scripts/generate.py runs/demo preview
& $py scripts/verify.py runs/demo/preview
~~~

打开 runs/demo/preview/list.html 检索海报，查看 page-篇号-宽度.jpg 手机截图。打开 runs/demo/preview/local-sample.html 可直接试用第一位收件人的互动贺卡。这个文件仅供本地展示，禁止上传。示例应得到 4 条记录、3 款海报、2 篇原文。重复运行请更换批次名。

## 准备真实批次

1. 按 [名单示例](examples/people.csv) 准备 UTF-8 CSV 或 XLSX，首行列名为称呼、分类、备注，仅称呼必填。多工作表用 --sheet 指定。粘贴名单由助手转换。
2. 按 [祝福示例](examples/wishes.json) 填写各组原文，未分类用空字符串键，例如 `{"祝福":{"":"新年快乐！"}}`。署名可省略。分类、备注不进入二维码。称呼和祝福都相同的记录共用第一条记录的图片目录，每人在清单中独占一行。
3. 让助手按 SKILL.md 接口制作 card.html 和 poster.html，放在同一设计目录。替换离线命令中名单、祝福文件、设计目录和输出批次这四个参数，运行 validate 和 preview。离线预览会处理整批，不能转发给收件人。
4. 所有个人文件保存在仓库外。不要把真实参考图、名单或批次提交到 GitHub。网页包含所有用到的祝福和署名。链接片段是可逆编码，不适合保密。AI 助手的数据处理取决于所用环境。

## 正式发布与真机核验

只在制作人同意公开、确认非敏感且已检查费用与期限后操作。只支持花生壳 Drop。需要 Node.js、npm 和花生壳 CLI。以下命令由制作人在本机交互终端执行，已有 CLI 和登录状态可跳过对应步骤。

~~~powershell
npm install -g @aweray/hsk-cli
hsk-cli ensure-ready
hsk-cli auth login
~~~

在官方页面自行扫码，不把登录输出复制到聊天或仓库。首次使用若 CLI 要求补全环境画像，按本机提示完成，已有画像不重复配置。确认当前账户归属。发布脚本使用 CLI 的 JSON 接口，若字段不兼容会停下。

~~~powershell
# 换成已预览且批准的真实批次路径
$batch = "runs/my-event"
& $py scripts/deploy.py $batch publish --approved-public
~~~

只发布批次内的 index.html。脚本核对预览指纹、登录状态、认领状态、资源状态、HTTPS 地址及网页字节。发布尝试写入 attempt.lock。命令中断或待认领时，先在花生壳控制台确认资源归属、有效期和状态，按页面提示认领。不得删除锁来重发。已有资源使用下列只读核验命令，若缺少 resource.txt 则在末尾追加 --id 和控制台资源编号。

~~~powershell
& $py scripts/deploy.py $batch check
& $py scripts/generate.py $batch proof
~~~

微信识别 proof 下的海报，核对称呼、原文、动画和重播。本人明确确认后才继续。

~~~powershell
& $py scripts/generate.py $batch final --wechat-confirmed
& $py scripts/verify.py "$batch/final"
~~~

每款含 poster.jpg、qr.png。final/list.html 为本地搜索清单，须保留相对目录。manifest.json 供复验使用。两者含个人数据，仅制作人保管。输出失败时不要分发半成品。保留旧版本，调整设计后另建批次。若公开页面未变可通过 check 复用已有资源，避免重复发布。

## 开发与发布

~~~powershell
& $py -m unittest discover -s tests -v
~~~

测试使用虚构数据与模拟托管响应，无需登录。详见 [验收记录](TESTING.md)。开源代码使用 MIT 许可证，第三方依赖、服务及用户素材各自遵循其原有条款。
