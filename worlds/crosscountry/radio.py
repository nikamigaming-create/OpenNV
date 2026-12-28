"""Trailer pickup script. Only the game dialogue goes into the ESP."""
from .booth import render,OUT

# A call from the road. Keep the same original voice as Kit.
NOTES={
    'rail':("Hey, you still at the Prospector? Put a quarter on the rail for me.",
        "warm, talking to an old friend on the phone, amused, a little out of breath"),
    'book':("Hang on. You're telling me you learned all that from a comic book?",
        "a quiet laugh of disbelief, familiar teasing, fast and dry"),
    'gear':("Bring something to shoot. And something for when they shoot back.",
        "plain and casual, slight pause, dry wit on the last two words"),
    'drink':("I meant medicine.",
        "exasperated, smiling, stress the word medicine, with a little sigh"),
    'bed':("Somewhere out there, I want a place of my own. A door that locks.",
        "a rare moment of hope, simple words, very warm, soft and a little wistful"),
    'saddle':("You put a saddle on a WHAT?",
        "startled, almost laughing, genuinely incredulous, pitch lifts at the end"),
    'wings':("I said get here fast. I didn't say fly.",
        "amused disbelief, light chuckle, quietly sarcastic, unhurried"),
    'kingman':("Can you do me a favor? Stop in Kingman. Room six.",
        "asking an old friend for help, suddenly quieter, concerned"),
    'road':("If you're heading east, take the high road.",
        "suddenly urgent, giving a friend directions, breathless, but still quiet"),
    'low':("The folks down below? They're waiting for you.",
        "a whisper, trying to tell a friend to turn back over a bad connection"),
    'end':("Save me a seat, will you?",
        "very soft, wistful, a smile with sadness in it, asking an old friend")
}

def takes(wanted=()):
    for i,(k,(line,how)) in enumerate(NOTES.items()):
        for suffix in ('a','b'):
            key=k+'-'+suffix
            if wanted and key not in wanted:continue
            if suffix=='a':yield 'call-'+key,'journey',line,how,8103+i*177,False
            else:yield 'call-'+key,'journey',line,'',22014+i*116,'line-1-0'

if __name__=='__main__':
    import sys
    render(takes(sys.argv[1:]),14)
