import subprocess
import sys
from pathlib import Path

from superevolve.comparison_record import record


def test_two_programs_changing_a_table_lose_nothing(tmp_path):
    code = ("import sys; from pathlib import Path; from superevolve.comparison_record import change\n"
            "for n in range(40): change(Path(sys.argv[1]), 'one', lambda found: found.setdefault('questions', {}).update({sys.argv[2] + str(n): {}}))")
    going = [subprocess.Popen([sys.executable, "-c", code, str(tmp_path), name], env={"PYTHONPATH": str(Path(__file__).parents[2] / "src")}) for name in "abc"]
    assert [one.wait() for one in going] == [0, 0, 0]
    assert len(record(tmp_path, "one")["questions"]) == 120
