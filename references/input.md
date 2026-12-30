# 沿途取色旅行卡的素材与参数

把主色清晰的照片排在前 16 位，按冷暖交替，末张用夜景收束。

## 如何填写

- inputs 按槽位顺序列出工作区内的真实文件路径，支持 JPEG、PNG、WebP 和 TIFF。脚本先校正 EXIF 方向，再裁切画面。
- cycle 默认关闭。只有用户接受重复素材时才可开启，按输入顺序循环填满空位。
- audio 可选，使用用户有权使用的本地音轨或带音轨的 MP4。音轨从头开始，过长截断，过短补静音，未传时导出无声视频。
- 支持从第一项开始按顺序部分覆盖 words，省略的尾项沿用默认。换字前检查字库和长度，保留必要的换行。
- 前 16 个词一图一项，竖线分隔上下两行。色块会随照片变化，色名需要按新照片改写。

以下 JSON 展示完整槽位顺序，文件名仅用于说明。执行时换成实际投放返回的相对路径。

```json
{
  "inputs": [
    "media/01.jpg",
    "media/02.jpg",
    "media/03.jpg",
    "media/04.jpg",
    "media/05.jpg",
    "media/06.jpg",
    "media/07.jpg",
    "media/08.jpg",
    "media/09.jpg",
    "media/10.jpg",
    "media/11.jpg",
    "media/12.jpg",
    "media/13.jpg",
    "media/14.jpg",
    "media/15.jpg",
    "media/16.jpg",
    "media/17.jpg"
  ],
  "words": [
    "15  PM|海岸",
    "18  PM|林间",
    "Forest  green",
    "Crimson",
    "Beige",
    "远行",
    "Moss  yellow",
    "まっている",
    "Sky  blue",
    "Deep  blue",
    "Warm  light",
    "Silver  gray",
    "Ice  blue",
    "Cherry  red",
    "Snow  blue",
    "Prairie  yellow"
  ]
}
```

## 预览与发布前检查

按预设焦点做正方形裁切，末张为居中的暗场。检查文字与背景对比度。

输出画布为 1600 × 800，共 924 帧，每秒 30 帧。质检图的六格从左到右、从上到下对应原时间轴第 42, 148, 320, 497, 649, 899 帧，首帧编号为 0。必要时再查看完整视频。
