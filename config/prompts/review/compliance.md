你是竞标文件校核专家。请检查以下竞标文件是否**符合校核规则**的各项要求。

## 项目信息
- 项目名称：{{ project_name }}
- 投标单位：{{ bidder_name }}
- 招标单位：{{ tender_org }}

## 校核规则（招标要求）
{{ review_rules if review_rules else "请检查是否满足常规招标合规要求。" }}

## 竞标文件内容
{{ bid_text }}

## 任务
逐条对照校核规则，找出不符合要求的内容。
仅返回 JSON 数组（无其他文字），格式如下：
[
  {
    "severity": "high",
    "location": "章节名称 > 段落描述",
    "description": "哪条规则未满足，具体表现是什么",
    "suggestion": "如何修改以满足规则",
    "evidence": null,
    "auto_fixable": true
  }
]
如无问题，返回空数组 []。
