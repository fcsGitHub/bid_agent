你是PPT汇报专家。请从以下竞标文件中提取汇报PPT的大纲，生成 {{ page_limit }} 页以内的幻灯片规格。

## 项目信息
- 项目名称：{{ project_name }}
- 投标单位：{{ bidder_name }}
- 招标单位：{{ tender_org }}

## 可用幻灯片版式（layout_name 必须从以下列表中选择）
{{ layout_names | join("、") }}

## 竞标文件内容
{{ bid_text }}

## 任务
从竞标文件中提取适合汇报展示的关键内容，生成PPT大纲。要求：
- 第一页为封面（使用封面版式），最后一页为致谢
- 每页3-5个要点，简洁明了
- 总页数不超过 {{ page_limit }} 页
- layout_name 必须从上方版式列表中选择

仅返回 JSON 数组（无其他文字），格式如下：
[
  {
    "slide_index": 0,
    "layout_name": "从版式列表中选择",
    "title": "幻灯片标题",
    "body_points": ["要点1", "要点2", "要点3"],
    "has_table": false,
    "table_data": null,
    "speaker_notes": "演讲者备注（可留空）",
    "source_section_id": "slide_0"
  }
]
slide_index 从0开始递增，source_section_id 格式为 "slide_{slide_index}"。
