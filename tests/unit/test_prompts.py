from pathlib import Path
from jinja2 import Template


def test_section_draft_prompt_renders():
    tmpl = Template(Path("config/prompts/generation/section_draft.md").read_text(encoding="utf-8"))
    result = tmpl.render(
        section_title="技术方案", project_name="测试项目", bidder_name="公司A",
        tender_org="某局", project_type="服务类", writing_instruction="描述架构",
        key_points=["微服务", "云原生"], evidence_chunks=[], word_limit=0,
    )
    assert "技术方案" in result
    assert "公司A" in result


def test_section_rewrite_prompt_renders():
    from backend.models.review import ReviewIssue, IssueSeverity, IssueCategory
    tmpl = Template(Path("config/prompts/generation/section_rewrite.md").read_text(encoding="utf-8"))
    issues = [ReviewIssue(
        issue_id="i1", severity=IssueSeverity.HIGH, category=IssueCategory.COMPLETENESS,
        location="第1章", description="缺少描述", suggestion="补充说明", auto_fixable=False,
    )]
    result = tmpl.render(
        section_title="第一章", original_content="原始内容", issues=issues, evidence_chunks=[]
    )
    assert "第一章" in result


def test_ppt_prompt_exists():
    from pathlib import Path
    ppt_dir = Path(__file__).parent.parent.parent / "config" / "prompts" / "ppt"
    assert (ppt_dir / "outline_extract.md").exists(), "Missing: outline_extract.md"

def test_ppt_prompt_renders():
    from pathlib import Path
    from jinja2 import Template
    ppt_dir = Path(__file__).parent.parent.parent / "config" / "prompts" / "ppt"
    tmpl = Template((ppt_dir / "outline_extract.md").read_text(encoding="utf-8"))
    rendered = tmpl.render(
        bid_text="本项目旨在构建智慧园区。",
        project_name="智慧园区",
        bidder_name="科技公司",
        tender_org="某市政府",
        page_limit=10,
        layout_names=["Title Slide", "Title and Content", "Blank"],
    )
    assert len(rendered) > 50
    assert "智慧园区" in rendered


def test_review_prompt_templates_exist():
    from pathlib import Path
    # Use absolute path anchored to this file to be cwd-independent
    review_dir = Path(__file__).parent.parent.parent / "config" / "prompts" / "review"
    for name in ("completeness", "consistency", "compliance", "evidence", "format", "fatal_risk"):
        assert (review_dir / f"{name}.md").exists(), f"Missing: {name}.md"

def test_review_prompts_render_without_error():
    from pathlib import Path
    from jinja2 import Template
    review_dir = Path(__file__).parent.parent.parent / "config" / "prompts" / "review"
    for name in ("completeness", "consistency", "compliance", "evidence", "format", "fatal_risk"):
        tmpl = Template((review_dir / f"{name}.md").read_text(encoding="utf-8"))
        rendered = tmpl.render(
            bid_text="测试竞标文件内容",
            review_rules="必须包含技术方案章节",
            project_name="智慧园区",
            bidder_name="科技公司",
            tender_org="某市政府",
            evidence_chunks=[],
        )
        assert len(rendered) > 50, f"{name}.md renders to empty string"
