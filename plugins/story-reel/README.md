# story-reel

给一个故事点子，做一条成片。卡通、像素或纸面半调。带了音频、歌词或肖像时，用它们做底稿，交出去的是代码画的那一层。

不维护连续剧，不续集。

## Usage

```
/story-reel <一个点子>
```

Examples:

```
/story-reel 我和 AI 女友在雨里共用一把伞，像素风
/story-reel 用这首歌的 mp3 和这张肖像做一条纸面半调短片
```

## What it does

1. 把点子收成一件事
2. 选定画风，写出分镜
3. 做成固定舞台的 HTML，`seek(t)` 决定每一帧
4. 按清单自检后再交付

画风见 `skills/story-reel/looks.md`。
