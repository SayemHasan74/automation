from typing import Any
import pytest
from guideforge.urlnorm import normalize_url

@pytest.mark.parametrize('url,clean,key',[
 ('https://www.instagram.com/reel/TEST123/?igsh=abc&utm_source=share#x','https://www.instagram.com/reel/TEST123','instagram:TEST123'),
 ('https://INSTAGRAM.com/reels/AbC9/?igshid=z','https://instagram.com/reels/AbC9','instagram:AbC9'),
 ('https://www.instagram.com/p/C0xyz/','https://www.instagram.com/p/C0xyz','instagram:C0xyz'),
 ('https://youtu.be/dQw4w9WgXc?si=secret','https://www.youtube.com/watch?v=dQw4w9WgXc','youtube:dQw4w9WgXc'),
 ('https://www.youtube.com/shorts/abcDEF12345?feature=share','https://www.youtube.com/watch?v=abcDEF12345','youtube:abcDEF12345'),
 ('https://www.youtube.com/embed/abcDEF12345/','https://www.youtube.com/watch?v=abcDEF12345','youtube:abcDEF12345'),
 ('https://m.youtube.com/watch?v=abcDEF12345&utm_medium=social&t=10','https://www.youtube.com/watch?v=abcDEF12345','youtube:abcDEF12345'),
 ('https://www.facebook.com/reel/123456789/?fbclid=abc','https://www.facebook.com/reel/123456789','facebook:123456789'),
 ('https://www.facebook.com/player/videos/987654321/','https://www.facebook.com/player/videos/987654321','facebook:987654321'),
 ('https://www.facebook.com/watch/?v=123456789&ref=share','https://www.facebook.com/watch?v=123456789','facebook:123456789'),
 ('https://fb.watch/AbCdE12/?utm_campaign=x','https://fb.watch/AbCdE12','facebook:AbCdE12'),
 ('https://www.tiktok.com/@gta/video/7123456789012345678?si=abc','https://www.tiktok.com/@gta/video/7123456789012345678','tiktok:7123456789012345678'),
 ('https://EXAMPLE.com/gta/guide/?b=2&a=1&utm_source=z#tip','https://example.com/gta/guide?a=1&b=2','other:https://example.com/gta/guide?a=1&b=2'),
])
def test_urls(url: Any,clean: Any,key: Any) -> Any:
    assert normalize_url(url)==(clean,key)
    assert normalize_url(clean)==(clean,key)

@pytest.mark.parametrize('url',['file:///test','no link','https://user:password@example.com/video'])
def test_invalid_url(url: Any) -> Any:
    with pytest.raises(ValueError): normalize_url(url)
