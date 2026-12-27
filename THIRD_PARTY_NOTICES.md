# Fitforge 2.0.0 第三方致谢与素材边界

下表依据项目调研记录及本地上游仓库的许可文件整理。表中列的是设计和实现参考，不表示 Fitforge 分发这些仓库、模型、数据集或其全部依赖。各项目名及商标归相应权利人所有，列名不代表合作或背书。

## 设计与代码参考

| 上游项目 | 许可与署名 | Fitforge 参考的内容 |
| --- | --- | --- |
| [sardrobe](https://github.com/omarkawach/sardrobe) | MIT · Copyright (c) 2026 Omar Kawach | 画布归一化坐标、图层与搭配变体 |
| [tandpfun-wardrobe](https://github.com/tandpfun/wardrobe) | MIT · Copyright (c) 2026 Open Wardrobe contributors | 多件衣物导入、结构化识别、透明图处理 |
| [wardrowbe](https://github.com/Anyesh/wardrowbe) | MIT · Copyright (c) 2026 Anish S. | 自托管衣橱、穿着日历和洗涤状态 |
| [mcp-wardrowbe](https://github.com/saya6k/mcp-wardrowbe) | MIT · Copyright (c) 2026 saya6k | 用 MCP 工具封装衣橱 HTTP 操作 |
| [kashhq-closet](https://github.com/kashhq/closet) | MIT · Copyright (c) 2026 kashhq | 获取造型上下文、推荐与反馈的会话流程 |
| [ai-wardrobe](https://github.com/AndyZhaoly/ai-wardrobe) | MIT · Copyright (c) 2026 Anish S. | 服装识别字段、结构化模型与配对提示 |
| [jennie-style-decoder](https://github.com/zzoudongni/jennie-style-decoder) | MIT · Copyright (c) 2026 Jennie Style Decoder contributors | 案例证据、适配规则、嵌图与校验流程。此处仅参考代码，上游明确排除第三方媒体、肖像、商标与品牌资源 |
| [outfit-formulas](https://github.com/andy-xie-week/outfit-formulas) | MIT · Copyright (c) 2026 Andy Xie (andy-xie-week) | 公式的成立条件、失败点和气候适配。上游 assets 目录的图片另按 [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) 授权，本包未采用 |
| [clothy](https://github.com/zironglv/clothy) | MIT · Copyright (c) 2026 OpenClaw Community - Clothy | 中文指令路由、画像和衣橱持久化分工 |
| [fashionpedia-api](https://github.com/KMnP/fashionpedia-api) | BSD-2-Clause · Copyright (c) 2020, Menglin Jia | 服装分类、部件与版型属性词汇。未打包数据集或示例照片 |
| [fashion-skill](https://github.com/googlarz/fashion-skill) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · Copyright (c) 2026 Dawid Piaskowski (googlarz) | 参考衣橱录入、平铺搭配与偏好沉淀流程。Fitforge 将其改写为中文交互、独立日期穿着反馈和本地公式进度逻辑，未照录上游正文。参见[许可全文](https://creativecommons.org/licenses/by/4.0/legalcode) |

## 研究边界与图片权利

- [Libre-Closet](https://github.com/Lazztech/Libre-Closet) 和 [mxrkiz-wardrobe](https://github.com/mxrkiz/wardrobe) 采用 AGPL-3.0，[closetlint](https://github.com/stephthegeek/closetlint) 采用 GPL-3.0。仅参考交互或数据交换思路，Fitforge 不直接搬运这些项目的源码。未明确许可的项目不作为可分发代码来源。
- Muse 公开演示包仅使用项目原创透明单品插画和标为 public_safe 的原创图版。公开包不提供第三方明星截图、上游图库、真实用户档案或个人照片。
- 私人包可能包含第三方平台画面、商品图、人物肖像、品牌标识和个人数据。原作品及肖像等权利归相应权利人，项目软件许可不涵盖这些素材。私用导出、裁切、去元数据或转换格式均不表示获得了再发布许可。请勿提交私人包到代码仓库或将其用作公共图库。向外部服务传输前，请先核实授权与隐私设置。

## MIT

以上各 MIT 项目的版权行见表。以下为共同许可正文。


Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## BSD-2-Clause · fashionpedia-api

Copyright (c) 2020, Menglin Jia
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this
   list of conditions and the following disclaimer.
2. Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND
ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE LIABLE FOR
ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES
(INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES;
LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND
ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
(INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
