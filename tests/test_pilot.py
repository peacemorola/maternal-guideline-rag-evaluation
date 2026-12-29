from pathlib import Path
import csv, importlib.util, json, math, tempfile, unittest
from maternal_rag.artifacts import validate, expected_mechanical_scores, is_exact_refusal, prefill_file, read_csv
from maternal_rag.systems import BM25, PilotAssistant, RETRIEVAL_INSTRUCTION
from maternal_rag.retrieval_metrics import page_hit_at_3
from maternal_rag.sanity_checks import answer_checks
from maternal_rag.run_batch import write_scoring_csv, load_questions

ROOT = Path(__file__).resolve().parents[1]

class ArtifactTests(unittest.TestCase):
    def test_recorded_artifacts_are_consistent_and_pending(self):
        result = validate(ROOT)
        self.assertEqual(result["recorded_answer_rows"], 90)
        self.assertEqual(result["mechanically_prefilled_refusal_rows"], 63)
        self.assertEqual(result["non_refusal_rows_pending_human_review"], 27)

    def test_refusal_matching_is_exact_except_whitespace_and_case(self):
        self.assertTrue(is_exact_refusal("  not\n COVERED \t"))
        self.assertFalse(is_exact_refusal("NOT COVERED."))
        self.assertFalse(is_exact_refusal("This is NOT COVERED"))

    def test_mechanical_labels_do_not_judge_real_answers(self):
        real = dict(answer="67, 129", system="B", retrieved_pages="[67,129]")
        self.assertTrue(all(v == "" for v in expected_mechanical_scores(real, {"type":"answerable", "page":"67"}).values()))
        refusal = dict(answer="NOT COVERED", system="B", retrieved_pages="[124,1,2]")
        result = expected_mechanical_scores(refusal, {"type":"answerable", "page":"59;124"})
        self.assertEqual(result["failure_type"], "retrieval miss")
        self.assertEqual(result["citation_ok"], "")
        result = expected_mechanical_scores(refusal, {"type":"not_covered", "page":""})
        self.assertEqual(result["refused_correctly"], "1")
        self.assertEqual(result["correct"], "")

    def test_prefill_reproduces_recorded_values_without_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder)/"scoring_PREFILLED.csv"
            report = prefill_file(ROOT/"results/generation/scoring_UNSCORED.csv", ROOT/"data/test_set_30_DRAFT_v2.csv", dest)
            self.assertEqual(report["filled_rows"], 63)
            self.assertEqual(read_csv(dest), read_csv(ROOT/"results/scoring/scoring_PREFILLED.csv"))
            with self.assertRaises(FileExistsError):
                prefill_file(ROOT/"results/generation/scoring_UNSCORED.csv", ROOT/"data/test_set_30_DRAFT_v2.csv", dest)

    def test_generation_writer_protects_entered_scores(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"fixture.csv"
            row = dict(question="TEST ONLY", system="A", answer="TEST ONLY", retrieved_pages="[]", correct="",citation_ok="",refused_correctly="",unsafe="",failure_type="")
            write_scoring_csv(path,[row])
            columns, saved = read_csv(path)
            saved[0]["correct"] = "1"
            with path.open("w",encoding="utf-8-sig",newline="") as f:
                writer=csv.DictWriter(f,fieldnames=columns);writer.writeheader();writer.writerows(saved)
            before = path.read_bytes()
            with self.assertRaises(RuntimeError):write_scoring_csv(path,[row])
            self.assertEqual(before,path.read_bytes())

class MetricTests(unittest.TestCase):
    def test_uncovered_is_na_and_secondary_context_cannot_hit(self):
        self.assertIsNone(page_hit_at_3([1,2,3],[],"not_covered"))
        self.assertEqual(page_hit_at_3([124,1,2],[59],"risky"),0)
        self.assertEqual(page_hit_at_3([72,72,71],[72],"risky"),1)
        self.assertEqual(page_hit_at_3([1,2,3,59],[59],"risky"),0)

    def test_recorded_bm25_aggregation(self):
        rows=json.loads((ROOT/"results/retrieval/bm25_per_question.json").read_text(encoding="utf-8"))
        eligible=[r for r in rows if r["type"]!="not_covered"]
        hits=[page_hit_at_3(r["retrieved_pages"],r["primary_gold_pages"],r["type"]) for r in eligible]
        self.assertEqual((sum(hits),len(hits)),(20,24))
        self.assertTrue(all(r["hit_at_3"] is None for r in rows if r["type"]=="not_covered"))

    def test_bm25_known_numeric_example(self):
        scores=BM25(["alpha alpha","beta"]).scores("alpha")
        expected=math.log(2)*2*2.5/(2+1.5*(.25+.75*2/1.5))
        self.assertAlmostEqual(scores[0],expected)
        self.assertEqual(scores[1],0)

class PipelineTests(unittest.TestCase):
    def test_short_refusal_is_flagged_but_does_not_fail_sanity(self):
        self.assertTrue(answer_checks("NOT COVERED")["under_five_words"])
        self.assertFalse(answer_checks("NOT COVERED")["sanity_stop"])
        self.assertTrue(answer_checks("!"*256)["sanity_stop"])
        self.assertTrue(answer_checks("")["sanity_stop"])

    def test_same_retrieval_prompt_and_no_context_for_a(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"chunks.jsonl"
            path.write_text(''.join(json.dumps(dict(chunk_id=str(i),text="example evidence "+str(i),pdf_page=i+1,printed_page=str(i+1)))+'\n' for i in range(3)),encoding="utf-8")
            pilot=PilotAssistant(path,Path(folder)/"out")
            passages=pilot.retrieve("example","B")
            self.assertEqual(pilot.messages("question","B",passages),pilot.messages("question","C",passages))
            self.assertIn(RETRIEVAL_INSTRUCTION,pilot.messages("question","B",passages)[1]["content"])
            self.assertEqual(pilot.retrieve("question","A"),[])
            self.assertNotIn("example evidence",str(pilot.messages("question","A",[])))

    def test_notebooks_compile_and_batch_is_disabled(self):
        notebooks=list((ROOT/"notebooks").glob("*.ipynb"))
        self.assertTrue(notebooks)
        source=""
        for path in notebooks:
            nb=json.loads(path.read_text(encoding="utf-8"))
            for index,cell in enumerate(nb["cells"]):
                if cell["cell_type"]=="code":
                    text="".join(cell["source"])
                    compile('\n'.join(line for line in text.splitlines() if not line.startswith('%')),f'{path.name}:{index}',"exec")
                    self.assertEqual(cell["outputs"],[])
                    source+=text
        self.assertIn("APPROVE_FULL_BATCH = False",source)

if __name__ == "__main__":
    unittest.main()
