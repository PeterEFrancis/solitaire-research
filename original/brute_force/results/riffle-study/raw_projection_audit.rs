use std::num::NonZeroU8;
use std::collections::HashSet;
use lonelybot::{card::Card,deck::{Deck,N_DECK_CARDS},engine::SolitaireEngine,moves::Move,pruning::NoPruner,shuffler::default_shuffle,standard::{Pos,StandardMove,StandardSolitaire},state::Solitaire};
fn mask(c:Card)->u64 {let v=c.rank()*4+c.suit();1u64<<(v^((v>>1)&2))}
fn copy_game(g:&StandardSolitaire)->StandardSolitaire {
    StandardSolitaire::from_midgame(g.get_hidden().clone(),g.get_piles().clone(),core::array::from_fn(|i|g.get_stack().get(i as u8)),g.get_deck().clone(),true)
}
fn moves(g:&StandardSolitaire)->Vec<StandardMove> {
    let mut result=Vec::new();
    result.push(StandardMove::DRAW_NEXT);
    if let Some(c)=g.get_deck().peek_current() {
        let m=StandardMove::new(Pos::Deck,Pos::Stack(c.suit()),c);
        if g.validate_move(&m) {result.push(m)}
        for to in 0..7 {let m=StandardMove::new(Pos::Deck,Pos::Pile(to),c);if g.validate_move(&m){result.push(m)}}
    }
    for from in 0..7 {
        if let Some(&c)=g.get_piles()[from].last() {
            let m=StandardMove::new(Pos::Pile(from as u8),Pos::Stack(c.suit()),c);
            if g.validate_move(&m){result.push(m)}
        }
        for &c in &g.get_piles()[from] {
            for to in 0..7 {let m=StandardMove::new(Pos::Pile(from as u8),Pos::Pile(to),c);if g.validate_move(&m){result.push(m)}}
        }
    }
    result
}
fn main() {
    let template:[Card;N_DECK_CARDS as usize]=core::array::from_fn(|i|Card::new((i/4) as u8,(i%4) as u8));
    let mut deck_cases=0;
    for len in 0..=24 {for offset in 0..=len {
        let initial=Deck::from_midgame(&template[..len],offset as u8,NonZeroU8::new(3).unwrap(),&template);
        let mut orbit=initial.clone();let mut seen=HashSet::new();let mut actual=0u64;
        while seen.insert(orbit.waste_iter().len()) {
            if let Some(c)=orbit.peek_current(){actual|=mask(c)}
            orbit.deal_once();
        }
        assert_eq!(initial.compute_mask(false),actual,"len={len},offset={offset}");
        if offset%3==0 || offset==len {
            let normalized=Deck::from_midgame(&template[..len],len as u8,NonZeroU8::new(3).unwrap(),&template);
            assert_eq!(initial.encode(),normalized.encode());
            assert_eq!(initial.compute_mask(false),normalized.compute_mask(false));
        }
        deck_cases+=1;
    }}
    println!("Rust deck orbit and pure-phase encoding checks: {deck_cases}");
    let mut random=2026121051u64;let mut tested=0u64;let mut states=0u64;let mut nonnull=0u64;let mut null=0u64;
    for seed in 0..500 {
        let mut game=StandardSolitaire::new(&default_shuffle(seed),NonZeroU8::new(3).unwrap());
        for step in 0..200 {
            let legal=moves(&game);
            let before=Solitaire::from(&game);
            for m in &legal {
                if matches!((m.from,m.to),(Pos::Deck,Pos::Deck)){continue}
                let mut after=copy_game(&game);after.do_move(m).unwrap();
                let projected=Solitaire::from(&after);
                let abstract_move=match (m.from,m.to) {
                    (Pos::Deck,Pos::Stack(_))=>Some(Move::DeckStack(m.card)),
                    (Pos::Deck,Pos::Pile(_))=>Some(Move::DeckPile(m.card)),
                    (Pos::Pile(_),Pos::Stack(_))=>Some(Move::PileStack(m.card)),
                    (Pos::Pile(from),Pos::Pile(_))=> {
                        if game.get_piles()[from as usize].first()==Some(&m.card) && !(m.card.is_king() && game.get_hidden()[from as usize].is_empty()) {Some(Move::Reveal(m.card))}else{None}
                    }
                    _=>panic!("unexpected physical class")
                };
                if let Some(am)=abstract_move {
                    let mut engine=SolitaireEngine::<NoPruner>::new(before.clone());
                    assert!(engine.do_move(am),"missing abstract move seed={seed},step={step},from={:?},to={:?},card={:?}",m.from,m.to,m.card);
                    assert!(engine.into_state().equivalent_to(&projected),"projection mismatch seed={seed},step={step},from={:?},to={:?},card={:?}",m.from,m.to,m.card);
                    nonnull+=1;
                } else {
                    assert!(before.equivalent_to(&projected),"null mismatch seed={seed},step={step}");null+=1;
                }
                tested+=1;
            }
            states+=1;
            if game.is_win(){break}
            random^=random<<13;random^=random>>7;random^=random<<17;
            let selected=&legal[(random as usize)%legal.len()];
            game.do_move(selected).unwrap();
        }
    }
    println!("Physical states={states}, legal progress/rearrangement moves={tested}, abstract nonnull={nonnull}, null={null}; all projections matched");
}
