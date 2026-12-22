# PRISMA — arquitetura do estado (revisão de design, fase 3, 2026-12-05)

Para quem vai mexer no código: **onde o estado mora, por onde ele muda e o que garante que ele não entorta**.
Cada regra aqui tem um teste que quebra se ela for desrespeitada (coluna "teste").

## 1. Onde o estado mora

| O quê | Onde | Quem muda |
|---|---|---|
| O show (cenas, mesa salva, saída, proteção…) | `tuning.py` (atribuições `NOME = valor`) + o módulo `tuning` carregado | **só** `dash_server._tx` |
| A MESA ao vivo: camadas (`overlays`) e pilhas (`bindings`) | `_state['overlays']`, `_state['bindings']` (dict compartilhado com o native) | **só** `_set_layers` / `set_bindings` (dash_server) |
| Preferências do painel (pele, MIDI, LEDs, cabos) | `src/tuning.painel.json` + `localStorage` (por chave, a mais nova) | o dash (`LS` → `/painel`) |
| Vista (zoom, seleção) | `localStorage` do perfil do dash | o dash |
| O que o motor mede (áudio, imagem, fps, caixa-preta) | `state[...]` do native | o native |

O native **lê** a mesa; quem escreve é o servidor (pedidos do dash, a grade, a troca de cena — esta roda no laço do GL
mas chama `dash_server.apply_scene`).

## 2. Gravar o `tuning.py`: um caminho só (`_tx`)

`_tx(path, {NOME: (texto_do_valor, valor)}, add={NOME: comentário})`:

1. trava (`_knob_lock`) e lê o arquivo;
2. acha a posição do **valor** de cada `NOME = ...` pelo AST (o `NOME = `, o comentário da linha e o resto do arquivo
   ficam intactos). Antes, cada setter tinha uma regex que dependia da formatação (o `}` na coluna 0, o valor numa linha só);
3. **confere antes de gravar**: o texto novo de cada valor relê igual ao valor (leitor de JSON, rápido; ou `literal_eval`).
   O `true`/`false`/`null` do JSON é recusado, porque no `tuning.py` vira `NameError` e o app não abre. Se a conferência
   falhar, **nada** é gravado;
4. grava atômico (temporário + `fsync` + `os.replace` + `fsync` da pasta);
5. corrige o módulo `tuning` na hora (o reload do native pode atrasar) e sobe a **revisão**.

As posições ficam guardadas: se o arquivo é o mesmo que o `_tx` acabou de gravar, ele não relê os ~100 KB. Gravar a mesa
leva 4 ms; gravar as cenas, 12 ms, num show de 96 KB.

**Teste:** self-check do `dash_server`: só o valor muda, qualquer formatação, posições com acento, recusa sem gravar,
posições guardadas = as relidas; e **ARQUITETURA**: `_write_atomic` e a trava do `tuning` não aparecem fora do `_tx`.

**Travas (fase 5).** O `_tx` grava um arquivo inteiro de cada vez, mas ler-mudar-gravar (ler as cenas, mudar uma, gravar) é de quem
chama. Três travas, sempre NESTA ordem:
1. `_SHOW_LOCK` (`_no_show`/`_trava_show`): cenas e a mesa no disco, um de cada vez (criar/renomear/apagar/mover cena,
   auto-save, GO, gravar a troca de cena);
2. `_GRID_LOCK`: só a mesa VIVA (mescla, grade, troca de cena no motor, o SSE lendo camadas + pilhas). Curta e **sem disco**: o motor
   pega ela no fim do quadro e não pode esperar um fsync;
3. `_knob_lock`: o arquivo (dentro do `_tx`).
Pegar a 1 segurando a 2 = deadlock; com `PRISMA_CHECK=1` vira erro. Gravar a mesa = `_grava_mesa`: a foto da mesa viva é tirada dentro
da trava do show (quem grava por último grava a mais nova) e as duas listas vão numa gravação. Cenas e a no ar juntas = `_write_show`.
Ao abrir, `_limpa_tmp` apaga o temporário de uma gravação que morreu no meio.
**Hot-reload.** O native recarrega o `dash_server.py` (`importlib.reload`) quando ele muda no disco: toda entrega com o app aberto. O
estado do módulo (revisão, histórico da mescla, travas, `_cfg`, a gravação pendente da grade) é declarado com `_fica(nome, novo)` e
SOBREVIVE (antes a revisão voltava a 0: as abas achavam todo SSE velho e uma desfazia a outra).
**Teste:** `tests/stress.py` — `disco` (kill -9 no meio: nunca meio arquivo; `.tmp` limpo; estragado volta o `.bom`),
`servidor_concorrente` (8 threads: nada some, nada trava), `recarga` (o reload no meio de duas abas) e `abas` (5 abas de verdade).

## 3. Invariantes: o que tem que valer depois de qualquer mudança

`dash_data.invariants(st)` (Python) e `invariants(st)` (dash5, mesma entrada, mesma saída) devolvem `[(código, detalhe)]`:

| Código | Regra |
|---|---|
| `id_repetido` | id único entre fileiras, staging/saída e itens das pilhas (átomo, máscara, alterador, MÃO) |
| `fio_solto` | todo `'@id'` lido (camada, entrada da fileira, entrada B de átomo) aponta para algo que existe (`'@-'` = sem entrada) |
| `movimento_divergente` | o mesmo `mod.id` tem a mesma receita em todo lugar (só `lo`/`hi`/`mais` são de cada knob) |
| `cena_repetida` | cenas com nome único (os bancos e as invariantes deles saíram em 2026-12-05) |

Pilha de fonte que saiu **não** é erro (fica lembrada): os ids dela não contam. O mapa do MIDI
mora só no dash e não entra.

**Quem confere:** com `PRISMA_CHECK=1` (testes, depuração), o servidor roda as invariantes depois de **cada** mudança e, quando
grava as cenas, também em cada cena guardada. Ele avisa `invariantes ->` no log e guarda em `_inv['hits']`. Ao vivo, sem a
variável, não roda nada. Os gestos conferem o estado do dash **e** os avisos do servidor depois de cada teste; os testes do
motor tratam `invariantes ->` no log como falha.
**Teste:** os mesmos casos (`dash_data._INV_CASES`) no self-check e no `t6_js_python_concordam`.

## 4. Mudar a mesa: comandos, revisão e mescla

**Revisão** (`rev`): número que só sobe, +1 a cada gravação e a cada mudança viva da mesa. Vai no SSE (`rev`) e em toda
resposta HTTP (`X-Prisma-Rev`).

**A camada de comandos do dash** é `post`/`postForm`. A mesa de um gesto vai num pedido só (fase 5): `postOverlays`/`postBindings`
marcam o que mudou e `mesaEnvia` manda `/mesa` `{overlays?, bindings?, save, base: {ov, b}}` numa microtarefa (antes eram dois pedidos e,
entre eles, o servidor, o motor e as outras abas viam camadas novas com pilhas velhas). O servidor troca as duas num LOTE
(`lote_da_mesa`: uma conferência das invariantes no fim). `/overlays` e `/bindings` continuam (scripts e testes). Todo POST passa por ali, exceto o upload de mídia e o `/quit`
(teste de ARQUITETURA no self-check). Cada pedido leva o id da aba (`X-Prisma-Client`); os da mesa (`/overlays`,
`/bindings`) levam também a revisão em que a aba se baseou (`X-Prisma-Base`). No PRÉ (12-21), a cena da mesa que a aba tem na mão vai em `X-Prisma-Cena`: a mescla e o disco são os DELA.

**O SSE só troca a mesa da aba quando:**
- a foto não é mais velha que a última mudança desta aba confirmada (`d.rev >= revMine`);
- não há pedido da mesa desta aba sem resposta (`inflight`: "reconciliar só com a confirmação do próprio pedido"; antes a
  aba adotava uma foto do meio da fila);
- não é durante um gesto (`TOUCH_MS`, arrastos).

**Duas abas, ou a aba e o MIDI.** O dash manda a lista inteira. Se outro (outra aba, pad do MIDI pela grade, o motor) mudou
essa lista depois da base desta aba, o servidor **mescla** (`dash_data.merge3`): aplica só o que esta aba mudou por cima do
que está lá agora.
- Fileiras e átomos são comparados por `id`; camadas, por `from`; campos, um a um.
- O mesmo campo mudado pelos dois: ganha o pedido mais novo.
- O histórico curto (256 revisões por lista) dá a base. Se ele já passou da base (fase 6: aba arrastando sem parar não adota o SSE e,
  mesclada, a base fica parada), vale a FOTO da base que essa aba guardou (`_mesa['fotos']`, uma por aba e lista); sem ela, 409.
- A CHAVE do nó (`file` + `dup`) mescla como um campo só (fase 5: o `file` de uma aba com o `dup` da outra deixava a pilha órfã).
- Depois de mesclar, o servidor conserta o que nenhuma das duas abas tinha: duas abas criaram a mesma fonte com o mesmo `dup` →
  `chaves_unicas` (a desta aba ganha um `dup` novo com a pilha dela); um cabo pra nó que a outra apagou → `solta_fios` (sai como o
  `removeRow` faria). Fora da mescla um fio solto é defeito de quem mandou: as invariantes acusam.
- Mesclado: a aba só avança a base quando adotar a mesa junta do SSE.

**Troca de cena = barreira.** Um gesto calculado na cena anterior não mescla na nova: o servidor responde 409, não aplica nada,
e a aba avisa e adota a cena nova. Base mais velha que o histórico também dá 409.
**Página recém-aberta:** sem base até adotar a primeira foto (sem isso, a base 0 mesclava contra a mesa de quando o app abriu).

**Teste:** self-check (`merge3`: campos de fileiras diferentes, mesmo campo, criar e apagar dos dois lados, fader numa camada
mais pad noutra da mesma saída, pilhas, a chave junta, `chaves_unicas`; `mesa_merge`: histórico, barreira, "só eu mexi"); gestos
`t6_duas_abas_mesclam` e `t6_troca_de_cena_nao_vaza`; `tests/stress.py estado` (Hypothesis: duas abas + a grade fazendo gestos
aleatórios no grafo, invariantes e `tuning.py` relido depois de cada passo).

## 5. O contrato dos módulos

`dash_data.MODULES` (servido no `/vocab` como `VOCAB.modules`, nada copiado à mão no JS): para cada tipo — fonte, átomo,
mistura, saída, alterador, evento (relógio e som), MÃO — a família, as portas que entram e saem (com o tipo do cabo: `img`
azul, `cv` laranja, `ev` verde), os controles desenhados, os eventos que recebe (o cabo de evento mora no destino: `acao`) e os
verbos do menu. `MODULE_CTRL_MENU` = o menu do direito num controle.

**Regra:** porta, controle ou item de menu novo entra no contrato **primeiro**.
**Teste:** `t6_contrato_dos_modulos` monta todos os tipos (incluindo átomo com B, com memória e com seletor) e acusa qualquer
coisa do canvas fora do contrato. Provado que acusa: tirar `knob` do átomo e `no palco` da saída dá 8 acusações.

**Fase 4:** fazer o código **usar** o contrato (o menu, a roda e o MIDI derivados do `MODULES`), não só ser conferido contra ele.

## 6. O motor troca só na fronteira do quadro

- O quadro desenha uma **fotografia**: `render_mix` recebe `overlays` e `bindings` uma vez por quadro.
- Toda mudança **troca a lista por uma nova**; nenhuma mexe por dentro da que o quadro está desenhando.
- A troca de cena (`scene_pending`) e as ações da grade quantizadas (`grid_q`) são aplicadas no fim do quadro, no laço do GL.
  Disco numa thread (`_persist_scene`).

**Teste:** self-check do `dash_server` ("FRONTEIRA DO QUADRO"):
- a fotografia antiga fica idêntica depois de grade, leitor, setters e mescla;
- com o GL rodando, `request_scene` só deixa pendente e a ação quantizada só entra na fila.

## Rotas do servidor (fase 4c)

Toda rota POST é uma função registrada com `@rota('/caminho')` na tabela `_POST`. Ela recebe `(raw, path, base)` e **devolve** a
resposta:
- dict ou list: JSON com 200;
- bytes: 200 com esse corpo;
- tupla `(código, tipo, corpo[, cabeçalhos])`: a resposta inteira.

O `do_POST` faz o comum. Erro do pedido ou de disco (`_ERRO_PEDIDO`) vira 400 com a mensagem; antes, cada rota tinha o seu
conjunto e 11 casos derrubavam a conexão. Os blocos do `tuning.py` saem de `_linhas` (lista, um item por linha) e `_linhas_dict`.
A refatoração foi provada contra uma gravação de 319 pedidos (308 respostas iguais; só os 11 que derrubavam mudaram) e com o
`tuning.py` final igual byte a byte.

## O dash não congela (fase 5)

O laço de quadros (`loop`) agenda o PRÓXIMO quadro antes de tudo: um erro num quadro aparece no console (e os testes acusam: erro de
JS = falha), mas o painel continua lendo o SSE e desenhando. Mexer num controle por qualquer caminho (arrasto, MIDI, roda, teclado) chama
`io.touch()`: o SSE não devolve o valor do servidor no meio do gesto.
**Teste:** `t6_evento_sem_modulo`; `tests/stress.py midi` (o valor final de cada knob = o último CC).

## O que ficou depois da fase 4

- `TOUCH_MS` continua como cinto de segurança. Com `inflight` e `rev` ele pode encolher, mas tirar exige medir os gestos.
- O dash ainda manda listas inteiras. Comandos menores (por exemplo, `layer_set`) deixariam a mescla quase sempre desnecessária.
- O código usar o contrato `MODULES` (§5): o menu e a roda derivados dele.
- Separar o dash em arquivos (4d): decisão do usuário (BACKLOG).
