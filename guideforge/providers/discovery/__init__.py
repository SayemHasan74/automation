from guideforge.providers.base import Candidate

class FakeDiscovery:
    def find(self, limit: int) -> list[Candidate]:
        return [Candidate(f"https://www.instagram.com/reel/FAKE{i}","GTA guide",1.0,{"fake":True}) for i in range(max(0,limit))]
