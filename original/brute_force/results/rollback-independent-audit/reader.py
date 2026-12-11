"""Read-only audit: no imports from the solitaire repository or collector."""
from __future__ import annotations

from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys
import time

import numpy as np

ROOT = Path('/Users/peterfrancis/Library/Mobile Documents/com~apple~CloudDocs/Programming/solitaire')
DATA = ROOT / 'original/brute_force/results'
OUTPUT = DATA / 'rollback-large-sample-independent-audit.json'
PROFILES = ('draw1_limited_rollback', 'draw1_unlimited_rollback',
            'draw3_limited_rollback', 'draw3_unlimited_rollback')
SPLITS = {'primary': (2500000, 2026121093), 'replication': (500000, 2026121094)}
NAMES = ('wins', 'foundations', 'peak_foundations', 'observed', 'cycles')
MODULUS = 1 << 64
MULTIPLIER = 0x9e3779b97f4a7c15
started = time.perf_counter()

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read_json(name):
    raw = (DATA / name).read_bytes()
    return json.loads(raw), sha(raw)

def close(a, b):
    assert math.isclose(a, b, rel_tol=0, abs_tol=2e-15), (a, b)

def wilson(wins, size):
    z = statistics.NormalDist().inv_cdf(.975)
    p, z2 = wins / size, z*z
    center = (p + z2/(2*size)) / (1 + z2/size)
    half = z * math.sqrt(p*(1-p)/size + z2/(4*size*size)) / (1 + z2/size)
    return [max(0., center-half), min(1., center+half)]

def compare_rate(row, wins, size):
    assert row['wins'] == wins and row['deals_reaching'] == size
    close(row['win_probability'], wins/size)
    for actual, expected in zip(row['wilson_95_ci'], wilson(wins, size)):
        close(actual, expected)

report, report_hash = read_json('rollback-large-sample-study.json')
protocol, protocol_hash = read_json('rollback-large-sample.protocol.json')
milestones, milestones_hash = read_json('rollback-large-sample-milestones.json')
selected, selected_hash = read_json('rollback-study.selected-policies.json')
assert report['complete'] is True and selected['complete'] is True
assert report['protocol_sha256'] == protocol_hash
assert report['original_study']['selected-policies_sha256'] == selected_hash
assert protocol['original_study']['selected-policies_sha256'] == selected_hash
assert milestones['source']['sha256'] == report_hash
assert report['foundation_progress_measure'] == protocol['foundation_progress_measure'] == 'maximum_during_attempt'
assert protocol['indexed_seed_multiplier'] == MULTIPLIER and math.gcd(MULTIPLIER, MODULUS) == 1
assert tuple(protocol['profiles']) == PROFILES and protocol['tiers'] == ['headline', 'scorecard']
assert protocol['streams'] == {key: {'deals': n, 'seed': seed} for key, (n, seed) in SPLITS.items()}
assert report['total_attempts'] == 24000000

# This independently enumerates the seed integers rather than calling or
# reproducing the collector's modular-offset overlap test.
seed_sets = {}
for split, (size, seed) in SPLITS.items():
    seed_sets[split] = np.arange(size, dtype=np.uint64) * np.uint64(MULTIPLIER) + np.uint64(seed)
    assert len(np.unique(seed_sets[split])) == size
overlap = np.intersect1d(seed_sets['primary'], seed_sets['replication'], assume_unique=True)
assert len(overlap) == 0
seed_fingerprints = {key: sha(values.astype('<u8', copy=False).tobytes()) for key, values in seed_sets.items()}
del seed_sets, overlap

rows, curves = [], {}
checkpoint_count = array_count = total_attempts = raw_bytes = curve_rows_checked = 0
all_array_paths = set()
checkpoint_hashes = {}
aggregate_counters = {}
for split, (size, seed) in SPLITS.items():
    assert report[split]['sample_size_per_variant'] == size and report[split]['test_seed'] == seed
    assert set(report[split]['variants']) == set(PROFILES)
    for profile in PROFILES:
        for tier, policy in (('headline', 'full'), ('scorecard', 'simple_eight')):
            row = report[split]['variants'][profile]
            if tier == 'scorecard':
                row = row['scorecard']
            assert row['sample_size'] == size and row['test_seed'] == seed
            assert row['variant'] == profile and row['policy'] == policy
            assert row['config'] == selected['variants'][profile]['config'] == protocol['policies'][tier][profile]['config']
            assert row['config']['allow_foundation_to_tableau'] is True
            assert row['selected_policies_sha256'] == selected_hash
            assert row['frozen_weights_sha256'] == protocol['policies'][tier][profile]['weights_sha256']
            assert row['foundation_progress_measure'] == 'maximum_during_attempt'
            assert row['max_steps'] == protocol['max_steps'] == 1000
            histograms = {name: np.zeros(1002 if name == 'cycles' else 53, dtype=np.int64)
                          for name in ('foundations', 'peak_foundations', 'observed', 'cycles')}
            win_histograms = {name: np.zeros_like(hist) for name, hist in histograms.items()}
            counters = {}
            n_total = wins_total = peak_above_final = deficit_total = 0
            raw_fingerprints = {name: hashlib.sha256() for name in NAMES}
            cursor = 0
            for chunk in row['chunks']:
                assert chunk['start_index'] == cursor
                n = min(250000, size-cursor)
                assert chunk['sample_size'] == n
                expected_path = f'rollback-large-sample-checkpoints/{tier}.{split}.{profile}.{cursor:07d}.json'
                assert chunk['file'] == expected_path
                raw_record = (DATA / expected_path).read_bytes()
                assert sha(raw_record) == chunk['sha256']
                checkpoint_hashes[expected_path] = sha(raw_record)
                record = json.loads(raw_record)
                assert record['complete'] is True and record['schema_version'] == 1
                assert (record['tier'], record['split'], record['variant'], record['policy']) == (tier, split, profile, policy)
                assert record['base_seed'] == seed and record['start_index'] == cursor
                assert record['sample_size'] == n and record['max_steps'] == 1000
                assert record['chunk_seed'] == (seed + cursor*MULTIPLIER) % MODULUS
                assert record['protocol_sha256'] == protocol_hash
                assert record['selected_policies_sha256'] == selected_hash
                assert record['frozen_weights_sha256'] == row['frozen_weights_sha256']
                assert record['config'] == row['config']
                assert record['binary_sha256'] == report['binary_sha256'] == protocol['build_manifest']['binary']['sha256']
                assert set(record['outcomes']) == set(NAMES)
                arrays = {}
                for name in NAMES:
                    evidence = record['outcomes'][name]
                    encoding = 'u16le' if name == 'cycles' else 'u8'
                    filename = f'rollback-large-sample-outcomes/{tier}.{split}.{profile}.{cursor:07d}.{name}.{encoding}.gz'
                    assert evidence['file'] == filename and filename not in all_array_paths
                    all_array_paths.add(filename)
                    compressed = (DATA / filename).read_bytes()
                    assert sha(compressed) == evidence['gzip_sha256']
                    assert compressed[4:8] == b'\0'*4
                    raw = gzip.decompress(compressed)
                    assert sha(raw) == evidence['sha256']
                    assert len(raw) == evidence['bytes'] == n * (2 if name == 'cycles' else 1)
                    arrays[name] = np.frombuffer(raw, dtype='<u2' if name == 'cycles' else 'u1')
                    raw_fingerprints[name].update(raw)
                    raw_bytes += len(raw)
                    array_count += 1
                w, final, peak, observed, cycles = [arrays[name] for name in NAMES]
                assert np.all((w == 0) | (w == 1))
                assert np.all(final <= peak) and np.all(peak <= 52)
                assert np.all((w == 1) == (final == 52)) and np.all((w == 1) == (peak == 52))
                assert np.all(observed >= peak) and np.all(observed >= 7) and np.all(observed <= 52)
                assert np.all(observed[w == 1] == 52)
                assert np.all(cycles >= 1) and np.all(cycles <= 1001)
                if row['config']['max_recycles'] is not None:
                    assert np.all(cycles <= row['config']['max_recycles']+1)
                chunk_wins = int(np.sum(w, dtype=np.uint64))
                final_total = int(np.sum(final, dtype=np.uint64))
                final_squared = int(np.sum(final.astype(np.uint64)**2))
                native = record['native_counters']
                assert native['benchmark_deals'] == native['model_attempts'] == n
                assert native['model_wins'] == chunk_wins and native['exact_fallbacks'] == 0
                assert native['model_foundation_cards'] == final_total
                assert native['model_foundation_cards_squared'] == final_squared
                assert 0 <= native['model_cutoffs'] <= n
                assert 0 <= native['model_steps'] <= n*1000
                for field in ('benchmark_outcomes_bytes', 'benchmark_foundations_bytes', 'benchmark_observed_bytes', 'benchmark_peak_foundations_bytes'):
                    assert native[field] == n
                assert native['benchmark_cycles_bytes'] == 2*n
                above = int(np.count_nonzero(peak > final))
                deficit = int(np.sum(peak.astype(np.int16)-final))
                assert above <= native['model_rollback_attempts'] <= n
                assert deficit <= native['model_foundation_returns'] <= native['model_steps']
                for key, value in native.items():
                    counters[key] = counters.get(key, 0) + value
                for name, histogram in histograms.items():
                    histogram += np.bincount(arrays[name], minlength=len(histogram))
                    win_histograms[name] += np.bincount(arrays[name][w == 1], minlength=len(histogram))
                wins_total += chunk_wins
                peak_above_final += above
                deficit_total += deficit
                cursor += n
                n_total += n
                checkpoint_count += 1
            assert cursor == n_total == size
            assert len(row['chunks']) == (10 if split == 'primary' else 2)
            assert row['wins'] == wins_total
            close(row['win_probability'], wins_total/size)
            for actual, expected in zip(row['win_wilson_95_ci'], wilson(wins_total, size)):
                close(actual, expected)
            final_total = sum(index*int(count) for index, count in enumerate(histograms['foundations']))
            final_squared = sum(index*index*int(count) for index, count in enumerate(histograms['foundations']))
            peak_total = sum(index*int(count) for index, count in enumerate(histograms['peak_foundations']))
            assert row['foundation_cards_total'] == final_total
            assert row['foundation_cards_squared_total'] == final_squared
            close(row['mean_foundations'], final_total/size)
            close(row['mean_peak_foundations'], peak_total/size)
            assert row['peak_exceeds_final_attempts'] == peak_above_final
            for key, counter in (('foundation_return_moves', 'model_foundation_returns'),
                                 ('foundation_return_attempts', 'model_rollback_attempts'),
                                 ('total_steps', 'model_steps'), ('cutoffs', 'model_cutoffs'),
                                 ('exact_fallbacks', 'exact_fallbacks')):
                assert row[key] == counters[counter]
            all_curves = {}
            for kind, name, minimum in (('foundation', 'peak_foundations', 0), ('observed', 'observed', 7)):
                count_tail = np.cumsum(histograms[name][::-1])[::-1]
                wins_tail = np.cumsum(win_histograms[name][::-1])[::-1]
                stored = row['curves'][kind]['rows']
                assert [item['threshold'] for item in stored] == list(range(minimum, 53))
                independently_counted = []
                for item in stored:
                    threshold = item['threshold']
                    n, wins = int(count_tail[threshold]), int(wins_tail[threshold])
                    compare_rate(item, wins, n)
                    independently_counted.append({'threshold': threshold, 'deals_reaching': n, 'wins': wins})
                    curve_rows_checked += 1
                all_curves[kind] = independently_counted
            curves[(tier, split, profile)] = all_curves
            cycle_count_tail = np.cumsum(histograms['cycles'][::-1])[::-1]
            cycle_wins_tail = np.cumsum(win_histograms['cycles'][::-1])[::-1]
            max_cycles = max(index for index, count in enumerate(histograms['cycles']) if count)
            assert row['cycles']['max_cycles'] == max_cycles
            assert [item['threshold'] for item in row['cycles']['rows']] == list(range(1, max_cycles+1))
            for item in row['cycles']['rows']:
                threshold = item['threshold']
                compare_rate(item, int(cycle_wins_tail[threshold]), int(cycle_count_tail[threshold]))
                curve_rows_checked += 1
            expected_cycle_histogram = [{'cycles': index, 'deals': int(count),
                                         'wins': int(win_histograms['cycles'][index])}
                                        for index, count in enumerate(histograms['cycles']) if 1 <= index <= max_cycles]
            assert row['cycles']['histogram'] == expected_cycle_histogram
            rows.append({'split': split, 'variant': profile, 'player': tier, 'policy': policy,
                         'sample_size': size, 'wins': wins_total, 'win_probability': wins_total/size,
                         'final_foundation_cards_total': final_total,
                         'final_foundation_cards_squared_total': final_squared,
                         'peak_foundation_cards_total': peak_total,
                         'mean_final_foundations': final_total/size, 'mean_peak_foundations': peak_total/size,
                         'peak_exceeds_final_attempts': peak_above_final, 'sum_peak_minus_final': deficit_total,
                         'foundation_return_moves_from_checkpoint_counters': counters['model_foundation_returns'],
                         'foundation_return_attempts_from_checkpoint_counters': counters['model_rollback_attempts'],
                         'concatenated_raw_array_sha256': {name: hasher.hexdigest() for name, hasher in raw_fingerprints.items()}})
            total_attempts += size
            aggregate_counters[(tier, split, profile)] = counters
            print('Verified', tier, split, profile, size, wins_total, flush=True)

# Verify every published headline milestone using the independently accumulated
# array histograms, including every prior threshold and exact integer crossing.
milestone_checks = 0
differences = []
agreements = fifty_agreements = 0
examples = []
for profile in PROFILES:
    for kind in ('foundation', 'observed'):
        for stored in milestones['variants'][profile]['curves'][kind]['milestones']:
            target = stored['target_percent']
            crossings = {}
            for split in SPLITS:
                candidates = curves[('headline', split, profile)][kind]
                crossing_index = next((index for index, item in enumerate(candidates)
                                       if item['deals_reaching'] > 0 and 100*item['wins'] >= target*item['deals_reaching']), None)
                actual = stored[split]
                if crossing_index is None:
                    assert actual is None
                    crossings[split] = None
                else:
                    item = candidates[crossing_index]
                    assert actual['threshold'] == item['threshold']
                    compare_rate(actual, item['wins'], item['deals_reaching'])
                    assert actual['already_at_deal'] == (item['threshold'] == candidates[0]['threshold'])
                    assert actual['already_won'] == (kind == 'foundation' and item['threshold'] == 52)
                    if crossing_index == 0:
                        assert actual['previous'] is None
                    else:
                        previous = candidates[crossing_index-1]
                        assert actual['previous']['threshold'] == previous['threshold']
                        compare_rate(actual['previous'], previous['wins'], previous['deals_reaching'])
                        assert previous['wins']*100 < target*previous['deals_reaching']
                    crossings[split] = item['threshold']
                milestone_checks += 1
            same = crossings['primary'] == crossings['replication']
            agreements += same
            fifty_agreements += same and target == 50
            if not same:
                differences.append({'profile': profile, 'kind': kind, 'target_percent': target,
                                    'primary_threshold': crossings['primary'], 'replication_threshold': crossings['replication']})
            if target in (50, 99):
                examples.append({'profile': profile, 'kind': kind, 'target_percent': target, **crossings})
assert milestones['summary']['agreements'] == agreements == 39
assert milestones['summary']['total_comparisons'] == 40
assert milestones['summary']['fifty_percent_agreements'] == fifty_agreements == 8
assert milestones['summary']['differences'] == differences
assert checkpoint_count == 96 and array_count == len(all_array_paths) == 480
assert total_attempts == 24000000 and raw_bytes == 144000000

for name, expected in (('rollback-large-sample-study.json', report_hash),
                       ('rollback-large-sample.protocol.json', protocol_hash),
                       ('rollback-large-sample-milestones.json', milestones_hash),
                       ('rollback-study.selected-policies.json', selected_hash)):
    assert sha((DATA/name).read_bytes()) == expected
audit = {'schema_version': 1, 'complete': True,
         'audited_utc': datetime.now(timezone.utc).isoformat(),
         'method': 'Independent read-only NumPy/gzip reader. No solitaire/collector/report-builder modules imported. Arrays were hashed, decoded and summarized independently; Wilson intervals used statistics.NormalDist and a direct formula.',
         'scope': 'All four variants x two players x two splits; every retained checkpoint and array; all published progress/cycle rows and all headline milestone crossings and preceding thresholds.',
         'source_report': {'file': 'rollback-large-sample-study.json', 'sha256': report_hash},
         'source_protocol': {'file': 'rollback-large-sample.protocol.json', 'sha256': protocol_hash},
         'source_milestones': {'file': 'rollback-large-sample-milestones.json', 'sha256': milestones_hash},
         'selected_policies_sha256': selected_hash, 'audit_reader_sha256': sha(Path(__file__).read_bytes()),
         'dataset_rows_checked': len(rows), 'total_policy_attempts_checked': total_attempts,
         'checkpoint_records_checked': checkpoint_count, 'gzip_arrays_checked': array_count,
         'uncompressed_array_bytes_checked': raw_bytes, 'progress_and_cycle_curve_rows_checked': curve_rows_checked,
         'win_counts_rates_and_wilson_intervals_match': True,
         'final_and_peak_foundation_counts_sums_squares_means_match': True,
         'pointwise_outcomes_foundations_peaks_observed_and_cycles_consistent': True,
         'all_chunk_gzip_and_raw_hashes_lengths_and_contiguous_indices_match': True,
         'primary_replication_separation': {
             'method': 'Enumerated each uint64 RNG seed and computed the exact sorted set intersection, independent of the collector overlap helper.',
             'primary_count': 2500000, 'replication_count': 500000, 'intersection_count': 0,
             'distinct_seeds_within_each_stream': True, 'indexed_seed_multiplier': MULTIPLIER,
             'seeds_uint64le_sha256': seed_fingerprints,
             'all_checkpoint_base_and_start_seeds_match_their_streams': True,
             'meaning': 'No repeated RNG seed indices between the streams. This does not assert that distinct random seeds can never produce the same card permutation.'},
         'milestone_checks': {'split_crossings_and_predecessors_checked': milestone_checks,
                              'primary_replication_comparisons': 40, 'agreements': agreements,
                              'fifty_percent_agreements': fifty_agreements, 'differences': differences,
                              'selected_examples': examples},
         'foundation_return_counter_limit': 'Return move and attempt totals match summed native checkpoint counters and satisfy array-derived peak-minus-final lower bounds. The retained per-deal arrays do not independently encode every return move or return attempt.',
         'inputs_stable_across_audit': True, 'data_rows': rows,
         'checkpoint_hashes_sha256': sha(json.dumps(checkpoint_hashes, sort_keys=True, separators=(',', ':')).encode()),
         'python': sys.version, 'numpy_version': np.__version__, 'elapsed_seconds': time.perf_counter()-started}
OUTPUT.write_text(json.dumps(audit, indent=2, allow_nan=False)+'\n')
print('Audit saved:', OUTPUT, flush=True)
