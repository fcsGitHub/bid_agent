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
