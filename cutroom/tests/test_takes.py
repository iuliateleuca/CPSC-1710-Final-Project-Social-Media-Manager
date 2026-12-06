import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from takes import propose, merge_cuts


def seg(*words):
    return [dict(words=[dict(word=w, start=a, end=b) for w, a, b in words])]


def kinds(items):
    return [i['kind'] for i in items]


def test_um_is_proposed_and_checked():
    items = propose(seg(('So', .2, .5), ('um', 1.0, 1.3), ('these', 1.35, 1.7), ('came', 1.7, 2.0), ('in.', 2.0, 2.4)), [])
    um = [i for i in items if i['kind'] == 'filler']
    assert len(um) == 1 and um[0]['checked'] and um[0]['text'] == 'um'
    assert 'um' in um[0]['context']


def test_filler_cut_stays_inside_neighbouring_words():
    items = propose(seg(('So', .2, .98), ('um', 1.0, 1.3), ('these', 1.31, 1.7), ('came', 1.7, 2.0), ('in.', 2.0, 2.4)), [])
    f = [i for i in items if i['kind'] == 'filler'][0]
    assert f['start'] >= .98 and f['end'] <= 1.31


def test_you_know_is_proposed_but_unchecked():
    items = propose(seg(('They', 0, .3), ("are", .3, .5), ('you', .6, .8), ('know', .8, 1.0), ('great.', 1.0, 1.4)), [])
    soft = [i for i in items if i['kind'] == 'soft_filler']
    assert len(soft) == 1 and soft[0]['checked'] is False


def test_long_pause_proposed_short_pause_ignored():
    items = propose(seg(('Hi', 0, .3)), [(3.0, 5.0), (7.0, 7.5)])
    assert kinds(items) == ['pause']
    assert items[0]['start'] > 3.0 and items[0]['end'] < 5.0


def test_repeat_ignores_filler_so_um_take_still_matches():
    words = seg(('So', 0, .3), ('um', .4, .6), ('these', .7, 1.0), ('just', 1.0, 1.3), ('came', 1.3, 1.6), ('in.', 1.6, 2.0),
                ('So', 5, 5.3), ('these', 5.3, 5.6), ('just', 5.6, 5.9), ('came', 5.9, 6.2), ('in.', 6.2, 6.6))
    items = propose(words, [])
    assert 'repeat' in kinds(items)
    rep = [i for i in items if i['kind'] == 'repeat'][0]
    assert rep['end'] < 5  # the LATER take is kept


def test_spoken_cue_is_cut():
    words = seg(('Okay', 0, .4), ('scratch', 1.5, 1.9), ('that.', 1.9, 2.3), ('Hello', 4, 4.4))
    assert 'cue' in kinds(propose(words, []))


def test_merge_cuts_only_uses_approved_ids_and_merges_overlap():
    items = [dict(id=0, start=1, end=2), dict(id=1, start=1.5, end=3), dict(id=2, start=5, end=6)]
    assert merge_cuts(items, [0, 1]) == [(1, 3)]
    assert merge_cuts(items, [2]) == [(5, 6)]
    assert merge_cuts(items, []) == []


def test_filler_between_words_does_not_split_the_sentence():
    # "So ... um ... these just came in": removing "um" must not turn "So" into its own sentence
    words = seg(('So', .2, .5), ('um', 1.0, 1.3), ('these', 1.35, 1.7), ('just', 1.7, 2.0), ('came', 2.0, 2.3), ('in', 2.3, 2.6), ('today.', 2.6, 3.0),
                ('So', 5.2, 5.5), ('these', 5.5, 5.8), ('just', 5.8, 6.1), ('came', 6.1, 6.4), ('in', 6.4, 6.7), ('today.', 6.7, 7.0))
    assert 'repeat' in kinds(propose(words, []))
