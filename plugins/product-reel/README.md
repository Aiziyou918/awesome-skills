# product-reel

新品发布宣传片，以及自媒体追新短片。交付一个固定舞台的 HTML：每一帧由 `seek(t)` 决定，界面按截图复刻，镜头之间有东西活着过渡，而不是一页页换幻灯片。

## Usage

```
/product-reel <产品或新闻>
```

Examples:

```
/product-reel 给记账 App 做一条 15 秒发布片，素材在 shots/
/product-reel 追新：今天这个模型降价了，竖屏，结尾留账号名
```

## What it does

1. 分辨是发布片还是追新片
2. 发布片先给三个不同的画面概念
3. 写出带衔接的分镜，再写合成
4. 交出前用清单自检

分镜例子见 `skills/product-reel/beats.md`。
