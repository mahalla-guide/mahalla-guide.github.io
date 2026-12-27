import pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
for name in ("publish-trigger","admin-users","business-export"):
    fn=(ROOT/f"supabase/functions/{name}/index.ts").read_text(encoding="utf-8")
    assert "x-client-info" in fn and "x-supabase-api-version" in fn, name
fn=(ROOT/"supabase/functions/publish-trigger/index.ts").read_text(encoding="utf-8")
assert 'daily_update: { file: "daily-source-update.yml"' in fn
assert 'overture_update: { file: "trusted-sources-update.yml"' in fn
assert 'wikidata_update: { file: "trusted-sources-update.yml"' in fn
assert "/actions/workflows/${wf.file}/dispatches" in fn  # workflow_dispatch
assert "repository_dispatch" not in fn and "/dispatches`" not in fn.replace("/actions/workflows/${wf.file}/dispatches","")
print("edge CORS + workflow dispatch sync tests passed")
