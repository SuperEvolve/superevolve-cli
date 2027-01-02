"""What once went wrong while a person worked on a table, and the test that keeps each from coming back. A test named here
cannot be taken away or renamed without this list (test_table_cases.py)."""

KEPT = {
    "A bad mark that was taken back showed again when the table was opened the next time": "test_a_bad_mark_taken_back_stays_back_when_the_table_is_opened_again",
    "Marking one answer bad marked the one beside it too": "test_the_same_words_with_different_files_are_two_answers",
    "An answer marked good did not become the expected one": "test_the_answer_called_good_is_the_expected_one_where_there_is_no_standard",
    "A question went back from its good answer to a worse one": "test_each_question_keeps_its_good_answer_and_has_a_bad_one_replaced",
    "An earlier answer could not be put back": "test_the_confirmed_answers_are_put_back_in_one_go",
    "A change of one criterion had every answer scored again, or none": "test_nothing_is_scored_that_was_not_scored_before_and_a_failure_is_told",
    "The standard answer was seen in one table of a task and not in another": "test_the_standard_answer_belongs_to_the_question_and_every_table_shows_it",
    "A rating made on one computer was lost on the other": "test_a_rating_travels_alone_and_the_later_one_stands",
    "A rating made offline was lost": "test_a_rating_made_offline_or_signed_out_goes_later",
    "A rating of an answer that is files was put on another answer": "test_a_rating_of_what_a_run_left_goes_by_its_files",
    "Tables stayed on the computer": "test_a_command_leaves_no_table_and_the_next_one_reads_it_from_the_workspace",
    "A table was not the same on another computer": "test_case",
}
