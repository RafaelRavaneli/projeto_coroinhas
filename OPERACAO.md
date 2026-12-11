# Operação e segurança

## Configurar acesso

O sistema exige login. Sem `APP_USERNAME` e `APP_PASSWORD_HASH`, as páginas do sistema respondem com erro 503 e não exibem os dados.

### No seu computador

1. Crie o ambiente virtual e instale as dependências (uma vez):

   ```powershell
   python -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
   ```

2. Copie o modelo de configuração para `.env` (o `.env` fica fora do Git):

   ```powershell
   Copy-Item .env.example .env
   ```

3. Abra o `.env` e preencha os valores. O próprio arquivo traz os comandos para gerar o hash da senha (`APP_PASSWORD_HASH`, entre aspas simples) e a chave de sessão (`FLASK_SECRET_KEY`). Em `GOOGLE_APPLICATION_CREDENTIALS`, informe o caminho absoluto da chave do Firebase, guardada fora da pasta do projeto.

4. Rode o sistema:

   ```powershell
   .venv\Scripts\python.exe app.py
   ```

O `app.py` lê o `.env` sozinho ao iniciar. Variáveis já definidas no ambiente têm prioridade sobre o arquivo.

### Na Vercel

O `.env` não é enviado no deploy. Configure as mesmas variáveis no painel (Settings → Environment Variables), usando `FIREBASE_SERVICE_ACCOUNT_JSON` no lugar de `GOOGLE_APPLICATION_CREDENTIALS`. Em produção, use HTTPS e defina `SESSION_COOKIE_SECURE=1`. O sistema não cria usuário ou senha padrão.

O `FLASK_SECRET_KEY` deve permanecer estável entre reinicializações. Ao trocar a senha, troque também essa chave para encerrar sessões existentes. Use `app.py` apenas para desenvolvimento local; em produção, execute pelo servidor WSGI do host.

## Firebase Firestore

O app usa Firestore para leituras e gravações por meio de `firebase_store.py` e `firestore_repository.py`. A autenticação do servidor não usa as regras de segurança do cliente; proteja a conta de serviço com IAM e mantenha as regras do Firestore fechadas para acesso direto de clientes.

No Vercel, configure `FIREBASE_PROJECT_ID=projeto-coroinhas` e `FIREBASE_SERVICE_ACCOUNT_JSON` com o conteúdo completo da chave da conta de serviço, apenas nos ambientes necessários. Nunca coloque a chave no Git, em arquivos `.env` versionados, nem em variáveis expostas ao navegador (`NEXT_PUBLIC_*`/`VITE_*`). Dê à conta de serviço somente a função IAM necessária para acessar Firestore e não compartilhe a chave no chat.

Para desenvolvimento local, mantenha o arquivo de credencial fora do repositório e defina `GOOGLE_APPLICATION_CREDENTIALS` para o caminho absoluto dele e `FIREBASE_PROJECT_ID=projeto-coroinhas` no `.env`. O app conecta ao Firestore quando uma rota acessa dados.

### Copiar SQLite para Firestore

Antes da cópia, pare a aplicação, faça backup do SQLite e configure as credenciais Firebase no PowerShell. Rode `python migrar_firestore.py` para ver somente a contagem local. A cópia exige a opção explícita `--apply` e só grava se todas as coleções de destino e o marcador de migração estiverem vazios. IDs são preservados como IDs de documentos; referências entre entidades são mantidas como IDs. Datas sem horário são armazenadas como texto ISO.

A migração não apaga nem altera o SQLite. Ao terminar, confira o marcador `_migrations/sqlite_v1` e as contagens gravadas. Se houver falha após o início da gravação, o marcador fica como `started`; não apague documentos nem repita automaticamente. Investigue o estado antes de retomar. O app agora usa Firestore; mantenha o SQLite e os backups preservados como cópia de segurança até validar produção.

## Backup do banco

O SQLite não é mais o banco ativo do app. Para preservar a cópia local anterior à migração, crie backup com:

```powershell
.venv\Scripts\python.exe backup_db.py
```

O script grava cópias verificadas em `backups/`, diretório ignorado pelo Git. Guarde backups em outro dispositivo ou serviço protegido. Para backup rotineiro do Firestore, use a exportação/backup do Google Cloud; o script `backup_db.py` cobre apenas o SQLite local antigo.

## Migração legada

`migrar.py` migra `instance/antigo.db` para `instance/paroquia.db`. Pare a aplicação e faça backup antes de migrar. O destino precisa estar vazio. O script cancela a operação se encontrar dados no destino, esquema incompleto ou origem ausente. Não execute sobre o banco atual, que já contém dados.

## Lembrete diário por e-mail

Todo dia por volta das 18h (horário de Brasília), a Vercel chama `/tarefas/lembrete-diario`, que envia para a coordenação um e-mail com a escala do dia seguinte: responsável e coroinhas de cada missa, vagas em aberto, conflitos com restrições e missas sem escala. Se não houver missa no dia seguinte, nada é enviado. O agendamento está em `vercel.json` (`crons`, 21h UTC) e só roda nos deploys de produção.

Configure na Vercel, em **Production**:

- `CRON_SECRET`: segredo longo e aleatório. A Vercel o envia sozinha no cabeçalho `Authorization` e a rota recusa chamadas sem ele.
- `EMAIL_REMETENTE` e `EMAIL_SENHA_APP`: conta que envia. No Gmail, ative a verificação em duas etapas e crie uma **senha de app** (Conta Google → Segurança → Senhas de app). Não use a senha normal da conta.
- `EMAIL_DESTINATARIOS`: quem recebe, separado por vírgula.
- Opcionais: `EMAIL_SMTP_HOST` e `EMAIL_SMTP_PORTA` (padrão `smtp.gmail.com` e `465`).

Para conferir o texto sem enviar, chame a rota com `?previa=1` e o mesmo cabeçalho:

```powershell
Invoke-RestMethod "https://projeto-coroinhas.vercel.app/tarefas/lembrete-diario?previa=1" -Headers @{ Authorization = "Bearer $env:CRON_SECRET" }
```
