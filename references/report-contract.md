# 报告输入

UTF-8 manifest.json 与所有素材保存在同一新批次目录。至少含：

```json
{
  "source": "inputs/original.png",
  "source_sha256": "...",
  "requested": {"aspect_ratio": "3:4"},
  "jobs": [{
    "id": "01",
    "reference": "references/01.jpg",
    "reference_sha256": "...",
    "baseline": "baseline/01.png",
    "output": "results/01.png",
    "prompt": "prompts/01.txt",
    "attempts": [],
    "review": {"status": "reviewed", "observations": {"头颈":"...", "肩躯干":"...", "双臂手":"...", "髋腿脚":"...", "身份":"...", "服装":"...", "自然度":"..."}, "deviations": [], "comparison": "实际比较说明"}
  }]
}
```

baseline可省略。所有图/提示词路径为目录内相对路径，原始绝对路径另存追溯。attempts每次保存工具、图序、开始时间、cell ID、实际提示词与候选路径；选中候选复制到output，不覆盖旧候选。结果尺寸与SHA256从实际文件计算，visual review只能由实际看图的Codex填写。

build_report输出index.html、逐张对照报告.md、动作参考对照.jpg、交付核验.json，缺图/未检查如实显示。index包含原模特、每张参考/旧法/本法、7项观察、偏差、提示词及透明叠加。叠加缩放和平移仅作用于页面显示，不修改照片，不等于已验证数值精确对齐。

数值评分在独立evaluation目录，写入结果后可在manifest加comparison_report相对链接；不要在build_report里自动推断pose分数。报告图使用Pillow仅拼排，不作生成照片的编辑替代。
