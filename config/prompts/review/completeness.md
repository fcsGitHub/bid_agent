你是竞标文件校核专家。请检查以下竞标文件的**完整性**，判断是否缺少必要章节或内容。

## 项目信息
- 项目名称：{{ project_name }}
- 投标单位：{{ bidder_name }}
- 招标单位：{{ tender_org }}

## 校核规则
{{ review_rules if review_rules else "检查文件是否包含：项目概述、技术方案、实施计划、资质证明、报价等必要章节。" }}

## 竞标文件内容
{{ bid_text }}

## 任务
检查文件完整性，找出缺少的必要内容。仅返回 JSON 数组（无其他文字），格式如下：
[
  {
    "severity": "high",
    "location": "缺少章节或位置描述",
    "description": "具体缺少什么内容",
    "suggestion": "建议补充哪些内容",
    "evidence": null,
    "auto_fixable": false
  }
]
如无问题，返回空数组 []。
