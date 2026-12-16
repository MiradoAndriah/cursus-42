try:
    import pygame
except ImportError:
    raise("importe pygame error")
from game import Game

"""initialiser le pygame pour etre utiliser"""
pygame.init()

W = 1080
H = 720

"""Titre de la fennetre"""
pygame.display.set_caption("little Game of Mi")
screen = pygame.display.set_mode((W,H))

"""importer une image"""
BG= pygame.image.load('assets/bg.jpg')
game = Game()
"""pour garder la fenetre ouvert"""
running = True

clock = pygame.time.Clock()
FPS = 60

while running:
    """Affiche l'arrière-plan (BG) en haut à gauche de l'écran (0, 0)."""
    screen.blit(BG, (0, -200))

    """applique l image de joueur"""
    screen.blit(game.player.image, game.player.rect)

    """recuperer les projectil de jouer"""
    for projectil in game.player.projectil:
        projectil.move()
    """appliquer l ensemble des image de mon groupe de projectil"""
    game.player.projectil.draw(screen)

    """recuperer les monstres"""
    for monster in game.all_monster:
        monster.forward()

    """aplique les image de goupe monstre"""
    game.all_monster.draw(screen)


    """VERIFIER quel touche presser"""
    if game.pressed.get(pygame.K_RIGHT) and game.player.rect.x + game.player.rect.width < screen.get_width():
        game.player.mouv_rigth()
    elif game.pressed.get(pygame.K_LEFT) and game.player.rect.x > 0:
        game.player.mouv_left()

    """Mis a jour de display"""
    pygame.display.flip()
    clock.tick(FPS)

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
            pygame.quit()
            print("close window")

        #touche presser
        elif event.type == pygame.KEYDOWN:
            game.pressed[event.key] = True

            if event.key == pygame.K_SPACE:
                game.player.launch_projectil()

        #touche non presser
        elif event.type == pygame.KEYUP:
            game.pressed[event.key] = False

