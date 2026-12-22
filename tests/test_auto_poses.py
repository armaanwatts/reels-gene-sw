from reela.expressions import choose

def test_emotions():
    poses=set('worried celebrating shocked confused smiling frustrated thinking'.split())
    for text, expected in [('I had no idea','confused'),('I was nervous but we won!','celebrating'),('We didn’t win','frustrated'),('I was excited','smiling'),('I was afraid','worried'),('I couldn’t believe it','shocked')]:
        assert choose(text,poses,0)==expected
    assert choose('I was confused',poses,1,'confused')=='thinking'
    assert choose('I won',{'portrait'},1,'portrait')=='portrait'
