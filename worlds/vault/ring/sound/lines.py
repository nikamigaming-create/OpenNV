"""Who speaks in the ring and what they say. The voices are described, not copied: nobody real is behind them.
Everybody first says something from ``FIRST`` in the voice described, and then all their lines in the voice that this made.

A name that ends in a number is one of several ways to say the same thing; the game takes one after the other."""

VOICES = {
    'caller': ("A veteran boxing ring announcer of the early 1950s at a stadium microphone, a big man with a ringing, high chest voice. He does not "
               "talk, he CHANTS: every phrase is held on one high, steady, ringing note, slow, vowels stretched long, every consonant crisp, then "
               "a full stop. On a name he climbs, holds the vowel very long, and lets it fall away. Proud, formal, enormous. No music, no crowd."),
    'committee': ("A prim, elderly American woman reading a public announcement over a loudspeaker. Precise, polite, completely unmoved, "
                  "slightly bored, every word very clear, moderate pace. No music."),
    'agnes': ("A stern American woman of sixty, secretary of a committee, thin dry alto voice, clipped and icy, quietly enjoying herself. "
              "Close microphone, no music."),
    'deacon': ("A very large, friendly butcher in his fifties from the American South, very deep warm bass voice, slow, jolly and a little "
               "menacing. Close microphone, no music."),
    'wick': ("A cheeky young woman of twenty-five, a boiler mechanic, raspy bright voice with a working-class American accent, quick, "
             "grinning, cocky. Close microphone, no music."),
    'pleasant': ("A smooth door-to-door insurance salesman of forty, silky light tenor, oily, smiling, exaggerated courtesy, American. "
                 "Close microphone, no music."),
}

FIRST = {
    'caller': "From the cold store, two hundred and ninety pounds!",
    'committee': "The committee reminds you that coughing counts as speaking. Please raise your hand first.",
    'agnes': "Item four. Somebody has been in the biscuits after nine o'clock. I have a list.",
    'deacon': "Well now, friend, don't you fret. I been cutting longer than you been standing.",
    'wick': "Relax, I've fixed worse. That pipe? That pipe's supposed to scream.",
    'pleasant': "Good morning! Have you ever wondered what becomes of your loved ones, after you... happen?",
}

FIGHTERS = dict(agnes='Agnes Marrow', deacon='Deacon Ham', wick='Wick', pleasant='Mister Pleasant')

CALLER = {
    'ladies': "Ladies... and gentlemen!",
    'grievance': "This is the main grievance of the evening!",
    'agnes_is0': "In this corner, the lady with the minutes!",
    'agnes_is1': "And in this corner, thirty years of unpaid overtime!",
    'agnes_name': "Agnes Marrow!",
    'deacon_is0': "From the cold store, two hundred and ninety pounds!",
    'deacon_is1': "He cuts it thick, and he cuts it himself!",
    'deacon_name': "Deacon Ham!",
    'wick_is0': "Out of the boiler room, and under full pressure!",
    'wick_is1': "From level nine, where the ceiling is low!",
    'wick_name': "Miss Wick!",
    'pleasant_is0': "And insured against everything, including you!",
    'pleasant_is1': "He is sorry for your loss, and he has not even started!",
    'pleasant_name': "Mister Pleasant!",
    'resolve': "Resolve it!",
    'round2': "Round two!",
    'round3': "Round three! Last chance to be reasonable!",
    'agnes_down0': "And down goes Agnes!",
    'agnes_down1': "The minutes will have to wait!",
    'deacon_down0': "Down goes the Deacon!",
    'deacon_down1': "The ham is on the floor!",
    'wick_down0': "Wick is out of steam!",
    'wick_down1': "Down goes Wick!",
    'pleasant_down0': "Down goes Mister Pleasant!",
    'pleasant_down1': "And he is not covered for that!",
    'agnes_special0': "She was never there!",
    'agnes_special1': "Look behind you!",
    'deacon_special0': "On ice!",
    'deacon_special1': "Fresh from the cold store!",
    'wick_special0': "Full steam!",
    'wick_special1': "Mind the doors!",
    'pleasant_special0': "He has a gun! He has always had a gun!",
    'pleasant_special1': "Always read the small print!",
    'big0': "Oh! That is going in the minutes!",
    'big1': "Right in the agenda!",
    'big2': "Somebody fetch a mop!",
    'big3': "That was not in the pamphlet!",
    'big4': "Now that was personal!",
    'row0': "And another! And another!",
    'row1': "Somebody write this down!",
    'nearly0': "Somebody is about to agree!",
    'nearly1': "That is nearly an apology!",
    'ten': "Ten seconds to be reasonable!",
    'conclude': "Conclude it!",
    'denied': "Denied!",
    'sold': "Sold! By the pound!",
    'closes': "Case... closed!",
    'childhood': "Second... Childhood!",
    'reconciled': "Reconciled!",
}

# What stands on the loudspeaker is what it says, so these are written there as well: board.hpp, endings.hpp.
COMMITTEE = {
    'session': "We are in session. Please take your places.",
    'even': "Nobody was looking. Once more, please.",
    'approves': "Second Childhood. The committee approves.",
    'serum': "The serum wears off by supper. The dignity does not.",
    'sorry': "The Apology. One for every blow, please.",
    'accepted': "Accepted. The committee is moved, and would like to go home.",
    'friday': "The notice may be inspected on the floor until Friday.",
    'hands': "The committee reminds you to wash your hands.",
    'restored': "Hot water has been restored. Thank you, whoever that was.",
    'crowbar': "Claims may be reopened with a crowbar.",
}
for who, name in FIGHTERS.items():
    COMMITTEE[f'{who}_point'] = f"A point for {name}."
    COMMITTEE[f'{who}_concludes'] = f"Kindly conclude the matter, {name}."
    COMMITTEE[f'{who}_member'] = f"Congratulations, {name}. It is a member."

# The endings are written in endings.hpp, the apologies in fighters.hpp. Lines of ``hits`` and ``hurts`` are nothing but cries.
OWN = {
    'agnes': {
        'throws0': "Point of order!", 'throws1': "You are out of order.",
        'motion': "Motion to reject. All in favour?", 'carried': "Carried.",
        'sorry0': "Item: the %. The secretary regrets it.", 'sorry1': "Item: the %. Regretted. Noted.",
        'rattles': "Regretted, regretted, regretted, noted, regretted, regretted, all of it regretted.",
        'enough': "Motion to stop! Motion to STOP! Seconded!",
        'hits': "Hah! ... Hyah! ... Hah!", 'hurts': "Ow! ... Oof! ... Ugh!",
    },
    'deacon': {
        'throws0': "Have a cold one, friend.", 'throws1': "This'll keep you fresh.",
        'hold': "Hold still, friend. I'm a professional.", 'fresh': "Fresh today! Who had the ribs?",
        'sorry0': "Sorry about the %, friend.", 'sorry1': "That % was meant for a brahmin.",
        'rattles': "Sorry, and that one, sorry, sorry, and that, and that, sorry, sorry, friend.",
        'enough': "All right! ALL RIGHT! I forgive the ham too!",
        'hits': "Hah! ... Hrrah! ... Huh!", 'hurts': "Oof! ... Ugh! ... Ow!",
    },
    'wick': {
        'throws0': "Coming through!", 'throws1': "Mind your knees!",
        'hot': "You know what this place hasn't got? Hot water.", 'second': "Give it a second.",
        'sorry0': "Sorry for the %. You were in the way.", 'sorry1': "Fine. The % too.",
        'rattles': "Sorry, sorry, sorry, sorry, sorry, sorry, sorry, sorry! Sorry.",
        'enough': "Stop being nice! It's HORRIBLE!",
        'hits': "Ha! ... Hyah! ... Hup!", 'hurts': "Ow! ... Oi! ... Ugh!",
    },
    'pleasant': {
        'throws0': "Do read the small print.", 'throws1': "Nothing personal. Sign here.",
        'drawer': "Let's find you the right drawer.", 'closed': "There. Your claim is closed.",
        'sorry0': "My sincerest apologies for the %.", 'sorry1': "The % was not covered. How embarrassing.",
        'rattles': "So sorry, terribly sorry, awfully sorry, deeply sorry, sorry, sorry, sign here, sorry.",
        'enough': "I'll sign! Whatever it is, I'LL SIGN!",
        'hits': "Hup! ... Hah! ... Hyah!", 'hurts': "Ow! ... Oof! ... Ouch!",
    },
}
BLOWS = ('Jab', 'Cross', 'Haymaker', 'Low kick', 'Legion Assault', 'Ranger Takedown', 'Khan Trick')
SPECIALS = dict(agnes='Point of Order', deacon='Cold Cut', wick='Full Steam', pleasant='Small Print')


def lines():
    all_ = {name: ('caller', text) for name, text in CALLER.items()} | {name: ('committee', text) for name, text in COMMITTEE.items()}
    for who, own in OWN.items():
        for name, text in own.items():
            if '%' not in text:
                all_[f'{who}_{name}'] = (who, text)
                continue
            for blow in (*BLOWS, SPECIALS[who]):
                all_[f"{who}_{name}_{blow.lower().replace(' ', '_')}"] = (who, text.replace('%', blow))
    return all_


IN_THE_GAME = lines()
# Only the film says these.
FILM = {
    'ice': ('caller', "He's put her on ice!"),
    'behind': ('caller', "She's behind him!"),
    'goodbye': ('caller', "Conflict... Resolution!"),
    'nobody': ('caller', "Nobody leaves unhappy."),
    'leaves': ('caller', "Nobody... leaves."),
    'kindly': ('committee', "Kindly conclude the matter."),
}
LINES = IN_THE_GAME | FILM
