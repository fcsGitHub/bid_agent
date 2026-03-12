你是竞标文件校核专家。请检查竞标文件中的关键主张是否有充分**证据支撑**。

## 项目信息
- 项目名称：{{ project_name }}
- 投标单位：{{ bidder_name }}
- 招标单位：{{ tender_org }}

## 竞标文件内容
{{ bid_text }}

## 知识库参考资料
{% for chunk in evidence_chunks %}
【来源：{{ chunk.source_file }}】
{{ chunk.content }}

{% endfor %}
{% if not evidence_chunks %}（知识库为空，请根据文件内容判断主张是否可能缺乏依据）{% endif %}

## 任务
找出文件中缺少证据支撑、可能被质疑的关键主张（特别是资质、业绩、技术指标等）。
仅返回 JSON 数组（无其他文字），格式如下：
[
  {
    "severity": "medium",
    "location": "章节名称 > 段落描述",
    "description": "哪个主张缺乏证据",
    "suggestion": "需要补充哪类证明材料",
    "evidence": "相关知识库摘录（如有）",
    "auto_fixable": false
  }
]
如无问题，返回空数组 []。
