"""Lembrete diário da escala para a coordenação, enviado por e-mail.

A Vercel chama a rota /tarefas/lembrete-diario uma vez por dia (Cron Jobs).
Este módulo só monta o texto e envia o e-mail; não altera escalas.

Configuração (variáveis de ambiente):
- EMAIL_REMETENTE: conta que envia (ex.: uma conta Gmail da paróquia)
- EMAIL_SENHA_APP: senha de app dessa conta (no Gmail: Conta Google → Segurança → Senhas de app)
- EMAIL_DESTINATARIOS: e-mails que recebem, separados por vírgula
- EMAIL_SMTP_HOST / EMAIL_SMTP_PORTA: opcionais; padrão smtp.gmail.com e 465 (SSL)
"""
import os
import smtplib
import ssl
from email.message import EmailMessage

DIAS = ['segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sábado', 'domingo']
MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto',
         'setembro', 'outubro', 'novembro', 'dezembro']


def config_email():
    """Configuração de envio a partir do ambiente; None se faltar algo obrigatório."""
    remetente = os.environ.get('EMAIL_REMETENTE', '').strip()
    senha = os.environ.get('EMAIL_SENHA_APP', '').strip()
    destinatarios = [e.strip() for e in os.environ.get('EMAIL_DESTINATARIOS', '').split(',') if e.strip()]
    if not remetente or not senha or not destinatarios:
        return None
    try:
        porta = int(os.environ.get('EMAIL_SMTP_PORTA', '465'))
    except ValueError:
        porta = 465
    return {
        'host': os.environ.get('EMAIL_SMTP_HOST', 'smtp.gmail.com').strip() or 'smtp.gmail.com',
        'porta': porta,
        'remetente': remetente,
        'senha': senha,
        'destinatarios': destinatarios,
    }


def enviar_email(assunto, texto, config):
    mensagem = EmailMessage()
    mensagem['Subject'] = assunto
    mensagem['From'] = config['remetente']
    mensagem['To'] = ', '.join(config['destinatarios'])
    mensagem.set_content(texto)
    contexto = ssl.create_default_context()
    if config['porta'] == 465:
        with smtplib.SMTP_SSL(config['host'], config['porta'], context=contexto, timeout=20) as servidor:
            servidor.login(config['remetente'], config['senha'])
            servidor.send_message(mensagem)
    else:
        with smtplib.SMTP(config['host'], config['porta'], timeout=20) as servidor:
            servidor.starttls(context=contexto)
            servidor.login(config['remetente'], config['senha'])
            servidor.send_message(mensagem)


def data_por_extenso(dia):
    return f'{DIAS[dia.weekday()]}, {dia.day} de {MESES[dia.month - 1]}'


def montar_lembrete(dia, missas, moldes, conflitos_escalas, conflitos_ajudantes, link=None):
    """Assunto e texto do e-mail com as missas de `dia` (já ordenadas por horário).

    Mostra, por missa: responsável, cada função com quem está escalado,
    vagas em aberto e conflitos com restrições.
    """
    vagas = 0
    conflitos = 0
    sem_escala = 0
    linhas = [f'Escala de amanhã, {data_por_extenso(dia)}', '']

    for missa in missas:
        molde = moldes.get(missa.tipo_missa, [])
        escalas = list(missa.escalas)
        cabecalho = f'{missa.data_hora:%Hh%M} · {missa.descricao} ({missa.tipo_missa})'
        linhas.append(cabecalho)
        linhas.append('-' * len(cabecalho))

        if not escalas:
            sem_escala += 1
            linhas.append('  Escala ainda não gerada.')
            linhas.append('')
            continue

        if missa.ajudante:
            responsavel = missa.ajudante.nome
            motivos = conflitos_ajudantes.get(missa.id)
            if motivos:
                conflitos += 1
                responsavel += f'  [CONFLITO: {"; ".join(motivos)}]'
        else:
            responsavel = 'EM ABERTO'
        linhas.append(f'  Responsável: {responsavel}')

        for item in molde:
            escala = next((e for e in escalas if e.funcao_atribuida == item['funcao']), None)
            if escala is None or escala.coroinha is None:
                vagas += 1
                linhas.append(f'  {item["funcao"]}: EM ABERTO')
                continue
            texto = f'  {item["funcao"]}: {escala.coroinha.nome}'
            motivos = conflitos_escalas.get(escala.id)
            if motivos:
                conflitos += 1
                texto += f'  [CONFLITO: {"; ".join(motivos)}]'
            linhas.append(texto)
        linhas.append('')

    resumo = []
    if vagas:
        resumo.append(f'{vagas} vaga(s) em aberto')
    if conflitos:
        resumo.append(f'{conflitos} conflito(s) com restrições')
    if sem_escala:
        resumo.append(f'{sem_escala} missa(s) sem escala')
    if resumo:
        linhas.append('Atenção: ' + ', '.join(resumo) + '.')
        linhas.append('Use "Gerar / corrigir escala" na página Escalas para resolver.')
    else:
        linhas.append('Tudo certo: todas as funções preenchidas e sem conflitos.')
    if link:
        linhas += ['', f'Abrir a escala: {link}']

    marca = ' (atenção)' if resumo else ''
    total = len(missas)
    assunto = f'Escala de amanhã{marca}: {total} {"missa" if total == 1 else "missas"} · {dia:%d/%m}'
    return assunto, '\n'.join(linhas) + '\n'
