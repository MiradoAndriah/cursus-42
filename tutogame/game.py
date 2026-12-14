from player import Player

#class representer le jeux
class Game:
    def __init__(self):
        self.player = Player()
        self.pressed = {}