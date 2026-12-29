<div align="center">

<img src="static/icon.svg" width="72" alt="HoraSala">

# HoraSala

**Espaço para boas ideias.**

Reservas de salas, agenda compartilhada e horários sem conflito.

![Python](https://img.shields.io/badge/Python-3.13-6959b8?style=flat-square)
![FastAPI](https://img.shields.io/badge/API-FastAPI-6959b8?style=flat-square)
![SQLite](https://img.shields.io/badge/Database-SQLite-6959b8?style=flat-square)
[![CI](https://github.com/jottave1/HoraSala/actions/workflows/ci.yml/badge.svg)](https://github.com/jottave1/HoraSala/actions)
[![MIT](https://img.shields.io/badge/Licença-MIT-6959b8?style=flat-square)](LICENSE)

[Executar](#executar) · [Testes](#testes) · [Configuração](#configuração)

<img src="docs/images/inicio.png" width="100%" alt="Interface inicial do HoraSala">

</div>

## Sobre

Uma implementação nova, com código, API e interface escritos para este projeto. Python cuida dos dados e das regras; HTML, CSS e JavaScript compõem a experiência web, sem Node ou build obrigatórios para executar.

<img src="docs/images/painel.png" width="100%" alt="Painel funcional do HoraSala">

## Executar

Requisito: **Python 3.13**. Na pasta do projeto:

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python server.py
```

No Linux/macOS, use `.venv/bin/python` nos dois últimos comandos.

Abra **http://localhost:8103**. O banco local é criado automaticamente em `data/`. A documentação da API fica em **http://localhost:8103/docs** e o schema em `/openapi.json`.

Com Docker:

```bash
docker compose up --build
```

O Compose usa um volume persistente e expõe a porta apenas na interface local do computador. Para configurar credenciais no container, passe variáveis no Compose ou um `env_file`; o `.env` não é copiado para a imagem.

## O que você pode fazer

- Consultar a agenda e as salas sem fazer login.
- Criar uma conta, entrar e encerrar uma sessão.
- Cadastrar, editar e excluir salas, com nome único e capacidade positiva.
- Reservar horários clicando nos espaços livres da agenda.
- Editar ou cancelar somente as reservas da própria conta.
- Filtrar por sala, data, nome e reservas próprias.
- Ver conflitos com o encontro, responsável e horário que já ocupam o espaço.
- Consultar o registro das próprias alterações.

<img src="docs/images/salas.png" width="100%" alt="Salas cadastradas na interface do HoraSala">

## Experimente

1. Abra a agenda e consulte as salas como visitante.
2. Clique em **Entrar** e **Explorar demo**, ou crie uma conta local.
3. Clique em um horário livre e dê um nome ao encontro.
4. Tente agendar outro encontro sobreposto: o servidor devolve HTTP 409 e a interface mostra o conflito.
5. Abra **Minhas reservas** para editar ou cancelar.

O horário de exibição é Brasília (UTC−3), inclusive no filtro diário. A agenda visual cobre 7h às 21h; a API aceita reservas fora dessa janela e a lista de reservas continua mostrando esses encontros. O backend compara intervalos em timestamps, incluindo reservas que atravessam a meia-noite. Horários adjacentes são permitidos.

## Regras e API

| Método | Rota | Finalidade |
| --- | --- | --- |
| POST | `/api/register`, `/api/login`, `/api/logout` | Conta e sessão |
| GET | `/api/me` | Perfil atual |
| GET / POST | `/api/rooms` | Consultar e cadastrar salas |
| PUT / DELETE | `/api/rooms/{id}` | Editar ou excluir uma sala |
| GET / POST | `/api/bookings` | Consultar ou criar uma reserva |
| PUT / DELETE | `/api/bookings/{id}` | Editar ou cancelar a própria reserva |
| GET | `/api/activity` | Histórico da própria conta |

Filtros de reservas: `date=AAAA-MM-DD`, `room=ID`, `mine=true` e `search=texto`. Escritas exigem sessão; consultas de salas e reservas são públicas. Cada edição de reserva informa `version` para detectar alterações concorrentes.

A verificação de sobreposição e a gravação acontecem na mesma transação SQLite com `BEGIN IMMEDIATE`. Excluir uma sala remove também suas reservas e exige confirmação na interface. Os testes cobrem cinco tipos de cenário, incluindo dois pedidos simultâneos para o mesmo horário.

## Escopo

Aplicação demonstrativa com SQLite, API FastAPI e interface própria em JavaScript. As consultas públicas exibem o nome de quem reservou, conforme o caráter compartilhado da agenda. Os cadastros de sala são compartilhados entre as contas autenticadas; reservas têm controle de autoria. Não há módulo de administração de organizações ou cobrança.

## Configuração

Copie `.env.example` para `.env`. Variáveis do sistema têm prioridade.

| Variável | Uso |
| --- | --- |
| `HOST`, `PORT` | Interface e porta do servidor |
| `PUBLIC_URL` | Origem aceita para escritas do navegador |
| `DATABASE_PATH` | Caminho do banco local |
| `DEMO_MODE` | `1` habilita demonstração; `0` desativa |
| `COOKIE_SECURE` | `1` para cookies de sessão sob HTTPS |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_TLS` | Transporte de e-mail |
| `SMTP_FROM`, `SMTP_USER`, `SMTP_PASSWORD` | Remetente e autenticação SMTP |

Sem SMTP, os e-mails permanecem na fila local. Configurar um provedor exige as credenciais do responsável pela instalação. Os testes não enviam e-mails reais. O worker local verifica a fila a cada dez segundos.

Para exposição pública, use HTTPS, uma origem explícita em `PUBLIC_URL`, `DEMO_MODE=0`, um banco novo sem contas fictícias e backup. Desativar o modo demo não apaga dados já existentes. Os projetos usam um único processo de aplicação e não têm infraestrutura distribuída.

## Estrutura

```text
server.py           Entrada da API e regras do produto
core.py             Persistência, sessões e fila de e-mails
platform_app.py     Inicialização e infraestrutura HTTP
static/             Interface e interações do navegador
test_api.py         Testes com banco temporário
docs/images/        Capturas da implementação nova
```

## Testes

```bash
python -m unittest -v
```

As suítes usam um banco temporário e cobrem os fluxos e falhas relevantes do produto. O workflow no GitHub também compila o Python e verifica a sintaxe do JavaScript, com execução automática em pushes e pull requests e acionamento manual por **Run workflow**.

A interface foi exercitada em Chrome com larguras de 1440 e 390 px. As capturas mostram dados fictícios usados na verificação local; não são números de clientes reais.

<details><summary>Interface no celular</summary>

<img src="docs/images/mobile.png" width="340" alt="Interface responsiva no celular">

</details>

## Licença

[MIT](LICENSE).
