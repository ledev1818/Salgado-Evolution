# Salgado-Survivors
Membros:
Enzo Liran,
Leo Lederman,
Thomas Moller

Explicação de como rodar o jogo:

1. Instale a dependência necessária: `pip install pygame`
2. Execute o arquivo principal: `python doguinho_survivors.py`

Controles:
- **WASD** ou **setas do teclado**: mover o personagem
- **1, 2, 3**: escolher melhoria ao subir de nível
- **R**: rerolar opções de melhoria (limitado) / reiniciar após game over
- **ESC**: pausar / retomar o jogo
- **F**: alternar tela cheia

Vídeo:

https://youtu.be/YxmVicbih60?si=UATzYcvhTi15dV8M 
---

## Sobre o desenvolvimento

Todo o código do jogo foi construído com o auxílio de IA, especificamente **Claude** e **Claude Code**. As imagens são uma mescla: parte foi gerada por IA via **ChatGPT**, e parte foi criada pelos próprios membros do grupo.

---

## Explicação do código

### Configuração e utilitários

O jogo roda em uma janela de 1280×720 a 60 FPS. No topo do arquivo ficam as constantes globais (tamanho da tela, limites do mapa, paleta de cores) e algumas funções matemáticas simples reutilizadas em todo o código: normalização de vetores (`vnorm`), interpolação linear (`lerp`) e clamping de valores (`clamp`).

### Efeitos visuais

Duas classes cuidam dos efeitos de tela:

- **`Particle`**: partículas físicas com velocidade, atrito, tamanho e fade.
- **`FloatingText`**: textos que sobem na tela ao longo do tempo, usados para mostrar dano, cura e avisos de chefes.

Exemplo — a cada frame, a partícula move, desacelera e diminui de tamanho até morrer:
```python
def update(self, dt):          # dt: tempo decorrido desde o último frame (em segundos)
    self.x += self.vx * dt     # self.vx: velocidade horizontal
    self.y += self.vy * dt     # self.vy: velocidade vertical
    self.vx *= 0.92            # fator de atrito: reduz a velocidade a cada frame
    self.vy *= 0.92
    self.size = max(0.5, self.size + self.grow * dt)  # self.grow: taxa de crescimento (negativa = encolhe)
    self.life -= dt            # self.life: tempo de vida restante; quando chega a 0, a partícula morre
```

### Coletáveis

Três tipos de itens aparecem no chão quando inimigos morrem:

- **`XPGem`**: gema azul que salta e depois é atraída pelo jogador ao entrar no raio de coleta. Concede experiência ao ser coletada.
- **`HealPickup`**: coração vermelho que restaura vida.
- **`MagnetPickup`**: ímã que, ao ser coletado, atrai automaticamente todas as gemas da tela por 10 segundos.

Exemplo — a `XPGem` se aproxima do jogador quando está dentro do raio de coleta, e é marcada como coletada ao encostar:
```python
def update(self, dt, player):               # player: referência ao objeto do jogador
    dx, dy = player.x - self.x, player.y - self.y  # vetor da gema até o jogador
    d = math.hypot(dx, dy)                  # d: distância até o jogador
    if d < player.pickup_radius:            # entrou no raio de atração
        nx, ny = vnorm(dx, dy)             # nx, ny: vetor normalizado (direção sem magnitude)
        self.x += nx * 950 * dt            # 950: velocidade de atração em pixels/s
        self.y += ny * 950 * dt
    if d < player.radius + 8:              # player.radius: raio de colisão do jogador
        self.collected = True              # sinaliza para o Game remover e conceder XP
```

### Projéteis

A classe `Projectile` é genérica e centraliza toda a lógica de projéteis do jogo. Ela aceita callbacks customizados (`draw_fn`, `update_fn`, `on_hit`) que permitem criar comportamentos muito diferentes — desde balas simples até poças que persistem no chão e causam dano por tick. Os atributos `pierce` (perfuração), `slow` (lentidão) e `dot` (dano por segundo) permitem que cada arma configure exatamente como seu projétil interage com os inimigos.

Exemplo — o Requeijão cria um projétil com `update_fn` customizado: ele voa em arco e, ao pousar, vira uma poça com raio maior e vida longa:
```python
def upd(p, dt):              # p: o próprio Projectile; dt: delta time do frame
    p.x += p.vx * dt; p.y += p.vy * dt   # move o projétil
    p._t += dt               # p._t: tempo de voo acumulado desde o disparo
    if p._t >= flight and not p._landed:  # flight: duração do arco até o ponto de pouso
        p._landed = True     # impede que pouse duas vezes
        p.vx = p.vy = 0      # zera a velocidade — fica estático no chão
        p.life = 4.5         # redefine o tempo de vida para durar como poça (em segundos)
        p.radius = 38        # aumenta o raio de colisão para cobrir uma área maior
```

### Armas

Todas as armas herdam da classe `Weapon`, que gerencia o cooldown e dispara automaticamente no inimigo mais próximo na tela. Ao subir de nível, cada arma alterna entre reduzir o cooldown (níveis ímpares) e aumentar o dano (níveis pares), e a cada 3 melhorias ganha um projétil extra.

Exemplo — a lógica de upgrade alterna entre velocidade e dano, e a cada 3 melhorias concede um projétil extra:
```python
def upgrade(self):
    self.level = min(self.max_level, self.level + 1)  # self.max_level: nível máximo da arma (5)
    if old_level % 2 == 1:            # nível ímpar → par: melhora velocidade de disparo
        self.cooldown_mult = max(0.35, self.cooldown_mult * 0.80)  # reduz cooldown em 20%, mínimo 0.35
    else:                              # nível par → ímpar: melhora dano
        self.damage_mult *= 1.25       # self.damage_mult: multiplicador aplicado ao dano base
    if self.total_upgrades % 3 == 0:  # self.total_upgrades: contador de upgrades acumulados
        self.extra_shots += 1          # self.extra_shots: projéteis adicionais por disparo
```

As seis armas disponíveis têm estilos bem distintos:

- **Pistola de Maionese**: rajadas rápidas de tiro direto.
- **Croissant Bumerangue**: vai até o inimigo e volta, perfurando tudo no caminho. Usa sprite rotacionado.
- **Requeijão**: arremessa manchas que pousam no chão e deixam os inimigos lentos.
- **Molho Apimentado**: projétil que causa dano contínuo (DoT) após o impacto. Usa sprite de pimenta.
- **Poça de Ketchup**: cria manchas sob o jogador que causam dano por tick a quem pisar.
- **Escudo de Calabresa**: fatias de calabresa giram em órbita ao redor do jogador, bloqueando projéteis inimigos e quebrando no contato com inimigos e projéteis.
- **RPG de Salsicha**: projétil de alta velocidade que explode ao atingir o alvo ou expirar, causando dano em área e tremor na tela.

### Passivos

Cinco melhorias passivas alteram atributos do jogador diretamente: HP máximo (Pão Extra), velocidade (Calor a Vapor), projéteis extras (Sementes de Gergelim), raio de coleta (Canudo de Plástico) e chance/dano de crítico (Sal e Pimenta). Os passivos são reaplicados do zero a cada frame para evitar acúmulo acidental.

Exemplo — cada passivo implementa apenas o método `apply`, que escreve direto nos atributos do jogador:
```python
class SteamHeat(Passive):
    name = "Calor a Vapor"    # nome exibido na interface de upgrades
    desc = "+8% de velocidade de movimento por nível."  # descrição exibida no card
    def apply(self, player):  # player: referência ao objeto Player
        player.speed_mult = 1.0 + 0.08 * self.level  # self.level: nível atual do passivo (1–5)
        # no nível 3, por exemplo: speed_mult = 1.24 → o jogador anda 24% mais rápido
```

### Inimigos

A classe base `Enemy` define o comportamento padrão: perseguir o jogador, receber dano, reagir a knockback, efeitos de lentidão e DoT. Cada inimigo derivado sobrescreve o método `ai` e/ou `draw` para ter comportamento e visual próprios.

Exemplo — a `CocaColaFizzer` sobrescreve `ai` para manter distância e atirar periodicamente, em vez de só perseguir:
```python
def ai(self, dt, game):                       # game: referência ao estado global do jogo
    dx, dy = game.player.x - self.x, game.player.y - self.y  # vetor do inimigo ao jogador
    d = math.hypot(dx, dy)                    # d: distância atual até o jogador
    nx, ny = vnorm(dx, dy)                    # nx, ny: direção normalizada (comprimento = 1)
    if d > 260:                               # zona segura: se aproxima para entrar em alcance
        self.x += nx * self.speed * dt        # self.speed: velocidade base do inimigo (80 px/s)
    elif d < 180:                             # muito perto: recua para manter distância
        self.x -= nx * self.speed * 0.7 * dt  # 0.7: recua mais devagar do que avança
    self.fire_t -= dt                         # self.fire_t: contador regressivo até o próximo disparo
    if self.fire_t <= 0 and d < 500:          # 500: alcance máximo de disparo
        self.fire_t = random.uniform(2.0, 3.5)  # recarrega com intervalo aleatório
        game.enemy_projectiles.append(Projectile(...))  # adiciona projétil à lista de projéteis inimigos
```

Os inimigos comuns incluem o **Pão de Queijo** , a **Coca-Cola**, o **Red Bull** e a **Coxinha** 

Os **elites** — **Esfiha de Carne** e **Pão de Mel** — têm barra de HP visível, mais vida e ataques especiais: a esfiha lança projéteis em leque, e o pão de mel deixa poças de mel que desaceleram o jogador.

Os **mini-chefes** que aparecem a cada 2 minutos são o **Rei Calabresa** (pizza giratória que dispara fatias e invoca minions de calabresa) e a **Matriarca da Empadinha** (invoca coxinhas e solta jatos de vapor em cone).

O **chefe final**, o **Cachorro-Quente Estragado**, aparece aos 10 minutos. Ele possui dois ataques especiais com aviso visual: uma rajada de projéteis em série e uma investida de alta velocidade que causa dano enorme ao acertar.

### Jogador

A classe `Player` gerencia movimento (WASD/setas), iframes de invulnerabilidade após dano, animação de sprite (caminhar vs parado, virar para o lado certo) e todas as estatísticas que os passivos modificam. O personagem é o **Doguinho**, desenhado com sprites pixel-art que alternam frames conforme o movimento.

Exemplo — o sprite correto é escolhido a cada frame com base no estado de movimento e na direção:
```python
if self.is_moving:                             # self.is_moving: True se alguma tecla de direção está pressionada
    frame_keys = ["doguinho_direito", "doguinho_esquerdo"]  # alterna entre os dois frames de caminhada
else:
    frame_keys = ["doguinho_normal", "doguinho_abaixado"]   # alterna devagar para simular respiração

key = frame_keys[self.anim_frame]              # self.anim_frame: 0 ou 1, alternado pelo timer de animação
use_iframe = self.iframe > 0 and int(self.iframe * 20) % 2 == 0  # self.iframe: tempo de invulnerabilidade restante; pisca enquanto > 0
img = sprites["iframe"][key] if use_iframe else sprites["normal"][key]  # "iframe": versão mais clara do sprite
if self.facing == -1:                          # self.facing: 1 = direita, -1 = esquerda
    img = pygame.transform.flip(img, True, False)  # espelha horizontalmente para o lado correto
```

### Loop principal e a classe `Game`

A classe `Game` é o centro do jogo. Ela mantém todas as listas de entidades (inimigos, projéteis, gemas, etc.) e coordena tudo no ciclo a cada frame:

1. **Update**: move o jogador, atualiza armas, spawna inimigos, resolve colisões (projéteis × inimigos, inimigos × jogador, poças × jogador), distribui XP, aplica passivos.
2. **Draw**: renderiza o chão em grade, depois gemas, poças, inimigos (ordenados por Y para simular profundidade), jogador, projéteis, partículas, textos flutuantes e a HUD.

O **sistema de spawn** escala dificuldade com o tempo: a taxa de spawn aumenta, os inimigos ficam mais fortes (HP, dano, velocidade) e elites e mini-chefes aparecem em intervalos fixos.

Exemplo — o intervalo entre spawns diminui com o tempo, e cada inimigo criado recebe multiplicadores de HP, dano e velocidade baseados no minuto atual:
```python
rate = clamp(1.0 - minute * 0.07, 0.15, 1.0)  # rate: segundos entre cada spawn; cai de 1.0 até 0.15
scale = 1.0 + minute * 0.18                    # scale: multiplicador de HP passado ao construtor do inimigo
e.dmg  = int(e.dmg  * (1.0 + minute * 0.10))  # e.dmg: dano base do inimigo, ajustado após criação
e.speed = e.speed   * (1.0 + minute * 0.025)  # e.speed: velocidade base, também ajustada após criação
# minute: tempo de jogo em minutos (self.time / 60.0)
```

O **sistema de XP e level up** pausa o jogo e apresenta 3 opções aleatórias entre novas armas, upgrades de arma, novos passivos e upgrades de passivo. O jogador tem um número limitado de rerolas por partida.

A **câmera** segue o jogador com interpolação suave e pode tremer (`shake`) ao receber dano ou explosões.

A função `main` cuida das telas de título (capa) e tutorial antes de iniciar a partida.
