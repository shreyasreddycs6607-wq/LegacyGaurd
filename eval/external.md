# External benchmark check

Canonical COBOL from each benchmark compiled with the LegacyGuard flags and checked with the benchmark's own tests; not a measure of test generation.

Compares the LegacyGuard compiler setup (GnuCOBOL `cobc -std=ibm -fsign=EBCDIC`)
on public tasks: the canonical COBOL is compiled and the benchmark's own tests are
run against it. This is not a measure of LegacyGuard's test generation.

## COBOL-JavaTrans

- tasks: 143
- compiled with LegacyGuard flags: 101
- tasks fully passed (benchmark's own tests): 69
- individual tests passed: 486 of 807

| task | tests | compiled | passed |
| --- | --- | --- | --- |
| `has_close_elements` | 4 | 1 | 4 |
| `separate_paren_groups` | 4 | 0 | 4 |
| `truncate_number` | 1 | 1 | 0 |
| `below_zero` | 3 | 1 | 3 |
| `intersperse` | 3 | 1 | 0 |
| `parse_nested_parens` | 3 | 1 | 0 |
| `filter_by_substring` | 3 | 1 | 2 |
| `sum_product` | 4 | 1 | 0 |
| `rolling_max` | 3 | 1 | 0 |
| `string_xor` | 3 | 1 | 3 |
| `longest` | 2 | 1 | 1 |
| `greatest_common_divisor` | 4 | 1 | 0 |
| `all_prefixes` | 3 | 1 | 3 |
| `string_sequence` | 3 | 0 | 2 |
| `count_distinct_characters` | 4 | 0 | 4 |
| `parse_music` | 5 | 1 | 0 |
| `how_many_times` | 4 | 0 | 4 |
| `sort_numbers` | 5 | 0 | 5 |
| `find_closest_elements` | 5 | 0 | 5 |
| `rescale_to_unit` | 5 | 1 | 0 |
| `strlen` | 3 | 1 | 0 |
| `largest_divisor` | 5 | 1 | 0 |
| `factorize` | 3 | 1 | 0 |
| `remove_duplicates` | 2 | 1 | 0 |
| `flip_case` | 3 | 0 | 3 |
| `concatenate` | 2 | 0 | 2 |
| `filter_by_prefix` | 2 | 0 | 2 |
| `get_positive` | 4 | 1 | 0 |
| `is_prime` | 10 | 1 | 10 |
| `unique` | 3 | 0 | 3 |
| `max_element` | 2 | 1 | 0 |
| `fizz_buzz` | 8 | 1 | 0 |
| `prime_fib` | 10 | 1 | 0 |
| `triples_sum_to_zero` | 7 | 0 | 7 |
| `car_race_collision` | 5 | 1 | 0 |
| `incr_list` | 3 | 1 | 0 |
| `pairs_sum_to_zero` | 4 | 0 | 4 |
| `change_base` | 6 | 1 | 6 |
| `triangle_area` | 3 | 1 | 0 |
| `fib4` | 4 | 0 | 4 |
| `median` | 3 | 1 | 0 |
| `is_palindrome` | 7 | 1 | 7 |
| `modp` | 7 | 1 | 0 |
| `remove_vowels` | 7 | 1 | 5 |
| `below_threshold` | 4 | 1 | 4 |
| `add` | 5 | 1 | 0 |
| `same_chars` | 7 | 1 | 7 |
| `fib` | 5 | 1 | 0 |
| `correct_bracketing` | 12 | 1 | 12 |
| `monotonic` | 6 | 1 | 6 |
| `common` | 4 | 0 | 4 |
| `largest_prime_factor` | 5 | 1 | 0 |
| `sum_to_n` | 5 | 1 | 0 |
| `derivative` | 4 | 0 | 4 |
| `fibfib` | 7 | 0 | 7 |
| `vowels_count` | 7 | 1 | 0 |
| `digitSum` | 8 | 1 | 0 |
| `fruit_distribution` | 7 | 1 | 0 |
| `pluck` | 7 | 1 | 0 |
| `search` | 5 | 1 | 0 |
| `strange_sort_list` | 5 | 1 | 0 |
| `triangle_area` | 9 | 0 | 9 |
| `will_it_fly` | 3 | 1 | 3 |
| `smallest_change` | 2 | 1 | 0 |
| `total_match` | 2 | 1 | 2 |
| `is_multiply_prime` | 5 | 0 | 5 |
| `is_simple_power` | 10 | 1 | 10 |
| `iscube` | 8 | 1 | 8 |
| `hex_key` | 6 | 1 | 0 |
| `decimal_to_binary` | 4 | 1 | 4 |
| `is_happy` | 8 | 1 | 8 |
| `numerical_letter_grade` | 2 | 1 | 2 |
| `prime_length` | 16 | 1 | 16 |
| `starts_one_ends` | 5 | 1 | 0 |
| `solve` | 5 | 0 | 5 |
| `add` | 2 | 1 | 0 |
| `anti_shuffle` | 7 | 1 | 7 |
| `sort_array` | 3 | 0 | 3 |
| `encrypt` | 8 | 0 | 8 |
| `next_smallest` | 4 | 1 | 0 |
| `is_bored` | 6 | 1 | 1 |
| `any_int` | 10 | 1 | 9 |
| `encode` | 5 | 1 | 4 |
| `skjkasdkd` | 3 | 0 | 3 |
| `count_up_to` | 10 | 0 | 10 |
| `multiply` | 8 | 1 | 0 |
| `count_upper` | 7 | 1 | 0 |
| `closest_integer` | 5 | 1 | 0 |
| `make_a_pile` | 5 | 1 | 0 |
| `words_string` | 6 | 1 | 6 |
| `choose_num` | 8 | 1 | 0 |
| `rounded_avg` | 12 | 0 | 0 |
| `unique_digits` | 3 | 0 | 3 |
| `by_length` | 1 | 1 | 1 |
| `f` | 4 | 1 | 0 |
| `even_odd_palindrome` | 8 | 1 | 0 |
| `count_nums` | 4 | 1 | 0 |
| `move_one_ball` | 3 | 1 | 3 |
| `exchange` | 3 | 0 | 3 |
| `odd_count` | 2 | 0 | 0 |
| `minSubArraySum` | 5 | 1 | 0 |
| `sort_array` | 3 | 0 | 3 |
| `select_words` | 7 | 0 | 7 |
| `get_closest_vowel` | 13 | 0 | 13 |
| `match_parens` | 12 | 1 | 12 |
| `maximum` | 3 | 1 | 0 |
| `solution` | 4 | 1 | 0 |
| `add_elements` | 3 | 1 | 0 |
| `get_odd_collatz` | 4 | 0 | 4 |
| `valid_date` | 16 | 0 | 16 |
| `is_sorted` | 4 | 1 | 4 |
| `intersection` | 8 | 1 | 8 |
| `prod_signs` | 4 | 1 | 0 |
| `tri` | 10 | 1 | 0 |
| `digits` | 7 | 1 | 0 |
| `is_nested` | 13 | 1 | 13 |
| `sum_squares` | 5 | 1 | 0 |
| `is_last_char_letter` | 10 | 1 | 8 |
| `can_arrange` | 2 | 1 | 0 |
| `is_equal_to_sum_even` | 8 | 1 | 8 |
| `special_factorial` | 4 | 1 | 0 |
| `file_name_check` | 26 | 0 | 26 |
| `sum_squares` | 2 | 1 | 0 |
| `words_in_sentence` | 7 | 0 | 7 |
| `simplify` | 13 | 1 | 13 |
| `order_by_points` | 4 | 1 | 0 |
| `specialFilter` | 3 | 1 | 0 |
| `get_max_triples` | 4 | 0 | 4 |
| `bf` | 7 | 0 | 7 |
| `sorted_list_sum` | 4 | 0 | 3 |
| `x_or_y` | 10 | 0 | 10 |
| `double_the_difference` | 4 | 1 | 0 |
| `compare` | 2 | 1 | 0 |
| `strongest_extension` | 4 | 0 | 4 |
| `cycpattern_check` | 6 | 1 | 6 |
| `even_odd_count` | 8 | 1 | 0 |
| `int_to_mini_roman` | 14 | 1 | 14 |
| `right_angle_triangle` | 11 | 1 | 11 |
| `find_max` | 4 | 0 | 3 |
| `eat` | 6 | 1 | 0 |
| `do_algebra` | 2 | 1 | 0 |
| `solve` | 8 | 0 | 8 |
| `generate_integers` | 4 | 0 | 4 |

## CobolCodeBench

- tasks: 46
- compiled with LegacyGuard flags: 45
- tasks fully passed (benchmark's own tests): 29
- individual tests passed: 29 of 46

| task | tests | compiled | passed |
| --- | --- | --- | --- |
| `task_func_01` | 1 | 1 | 1 |
| `task_func_02` | 1 | 1 | 1 |
| `task_func_03` | 1 | 1 | 0 |
| `task_func_04` | 1 | 1 | 1 |
| `task_func_05` | 1 | 1 | 1 |
| `task_func_07` | 1 | 1 | 1 |
| `task_func_08` | 1 | 1 | 1 |
| `task_func_09` | 1 | 1 | 0 |
| `task_func_10` | 1 | 1 | 1 |
| `task_func_11` | 1 | 1 | 1 |
| `task_func_12` | 1 | 1 | 1 |
| `task_func_13` | 1 | 1 | 1 |
| `task_func_14` | 1 | 1 | 1 |
| `task_func_15` | 1 | 1 | 0 |
| `task_func_16` | 1 | 1 | 0 |
| `task_func_17` | 1 | 0 | 0 |
| `task_func_18` | 1 | 1 | 1 |
| `task_func_19` | 1 | 1 | 0 |
| `task_func_20` | 1 | 1 | 0 |
| `task_func_21` | 1 | 1 | 0 |
| `task_func_22` | 1 | 1 | 1 |
| `task_func_23` | 1 | 1 | 0 |
| `task_func_24` | 1 | 1 | 1 |
| `task_func_25` | 1 | 1 | 1 |
| `task_func_26` | 1 | 1 | 0 |
| `task_func_27` | 1 | 1 | 0 |
| `task_func_28` | 1 | 1 | 1 |
| `task_func_29` | 1 | 1 | 1 |
| `task_func_30` | 1 | 1 | 0 |
| `task_func_31` | 1 | 1 | 1 |
| `task_func_32` | 1 | 1 | 1 |
| `task_func_33` | 1 | 1 | 1 |
| `task_func_34` | 1 | 1 | 1 |
| `task_func_35` | 1 | 1 | 1 |
| `task_func_36` | 1 | 1 | 1 |
| `task_func_37` | 1 | 1 | 1 |
| `task_func_38` | 1 | 1 | 1 |
| `task_func_39` | 1 | 1 | 1 |
| `task_func_40` | 1 | 1 | 1 |
| `task_func_43` | 1 | 1 | 1 |
| `task_func_44` | 1 | 1 | 0 |
| `task_func_45` | 1 | 1 | 0 |
| `task_func_47` | 1 | 1 | 0 |
| `task_func_48` | 1 | 1 | 0 |
| `task_func_49` | 1 | 1 | 0 |
| `task_func_55` | 1 | 1 | 1 |

