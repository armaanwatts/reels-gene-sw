"""Local, deterministic selection for both script previews and planning."""
import re

RULES = [
    ('trophy-picking celebrating proud', 'picked up the trophy|received the trophy|award|awards|medal|certificate|winner|champion|first place|achievement'),
    ('pointing-up idea celebrating', 'big idea|breakthrough|light bulb|realized|figured it out|aha'),
    ('presenting explaining', 'here is how|this is how|let me show|introducing|presenting|show you'),
    ('typing-laptop coding-focused', 'debugged|deploy|deployed|repository|github|built|coding|code|programming'),
    ('reading-book study', 'read|book|chapter|learned|lesson|research|studied'),
    ('writing-notes study', 'notes|write this down|wrote|plan|planning|roadmap|checklist'),
    ('phone-call confused', 'called|call|message|texted|phone rang|voicemail'),
    ('money-counting celebrating', 'money|revenue|profit|rich|paid|salary|funding|investment'),
    ('praying hopeful', 'hope|wish|please|fingers crossed|manifest'),
    ('crying sad', 'cry|crying|tears|miss|missed|goodbye|loss'),
    ('angry-pointing frustrated', 'angry|rage|unfair|ridiculous|annoyed|irritated'),
    ('nervous-sweaty worried', 'sweaty|panic|terrified|deadline|interview|waiting|uncertain'),
    ('relief smiling', 'not worried|not scared|no longer afraid|relieved|finally over|sigh of relief'),
    ('frustrated facepalm worried', "didn't win|didn't work|did not work|did not win|not happy|failed|failure|crashed|frustrated|angry|rejected|gave up|gussa"),
    ('confused thinking shrugging', "no idea|didn't know|don't know|couldn't understand|confused|clueless|pata nahi|samajh nahi"),
    ('shocked confused', "couldn't believe|could not believe|shocked|surprised|unexpected|out of nowhere|what the hell"),
    ('worried tired thinking', 'worried|afraid|anxious|nervous|pressure|scared|sad|stress|lost confidence|heartbroken|darr'),
    ('laughing smiling', 'laughed|laughing|funny|hilarious|joke|haha|pretty normal'),
    ('tired sleeping', 'exhausted|tired|burnt out|no sleep|all night'),
    ('celebrating award smiling', 'won|made it|nailed it|pulled it off|celebrate|succeeded|victory|we did it|jeet'),
    ('smiling heart', 'happy|excited|loved|love|proud|khush'),
    ('thankful heart','thanks|thank you|grateful|shukriya'),
    ('standing-confident arms-crossed','confident|determined|ambitious|never give up'),
    ('thinking idea','wondered|dreams|dreamed|curious|curiosity|thinking|what if|imagine'),
    ('pitching presenting','pitched|pitch|investors|pitching'),
    ('exams study','boards|exam|exams'),
    ('coding-laptop working-desktop','coding|code|programming|software'),
    ('debate presenting','debates|public speaking|on stage'),
    ('filming camera','content creation|vlogging'),
    ('study books','school|studying|college|university'),
    ('travel map','abroad|london|moved to'),
    ('launch idea','launched|started a company|startup'),
    ('explaining presenting','talked|talkative|questions|let me explain'),
]

def choose(text, available, index, previous=None):
    clause = re.split(r'\b(?:but|however|lekin)\b', text.lower().replace('’', "'"))[-1]
    line = ' ' + ' '.join(re.findall(r"[a-z0-9']+", clause)) + ' '
    for poses, cues in RULES:
        if any(' '+cue+' ' in line for cue in cues.split('|')):
            options = [p for p in poses.split() if p in available]
            if options:
                return next((p for p in options if p != previous), options[0])
    for p in sorted(available, key=lambda x: (-len(x), x)):
        if p not in ('yes','no','profile','standing','sitting') and ' '+p.replace('-',' ')+' ' in line:
            return p
    neutral = ['portrait','explaining','standing-casual','presenting','standing-confident']
    candidates = ['skeptical','confused','thinking'] if '?' in clause else neutral[index%5:] + neutral[:index%5]
    return next((p for p in candidates + sorted(available) if p in available and p != previous), previous)
