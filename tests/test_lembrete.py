from datetime import datetime, timedelta

import pytest

import app as app_module
import lembretes
from tests.helpers import Cenario


SEGREDO = 'segredo-de-teste'


@pytest.fixture
def ambiente(monkeypatch):
    monkeypatch.setenv('CRON_SECRET', SEGREDO)
    monkeypatch.setenv('EMAIL_REMETENTE', 'paroquia@example.com')
    monkeypatch.setenv('EMAIL_SENHA_APP', 'x')
    monkeypatch.setenv('EMAIL_DESTINATARIOS', 'a@example.com, b@example.com')
    enviados = []
    monkeypatch.setattr(lembretes, 'enviar_email', lambda assunto, texto, config: enviados.append((assunto, texto, config)))
    return enviados


def amanha(hora):
    dia = app_module.agora_local().date() + timedelta(days=1)
    return datetime(dia.year, dia.month, dia.day, hora)


def chamar(client, segredo=SEGREDO, **params):
    headers = {'Authorization': f'Bearer {segredo}'} if segredo else {}
    return client.get('/tarefas/lembrete-diario', headers=headers, query_string=params)


def test_sem_segredo_correto_recusa_e_nao_envia(ambiente):
    c = Cenario()
    acolitos, coroinhas = c.elenco()
    c.missa_completa(amanha(19), acolitos + coroinhas)
    client = app_module.app.test_client()  # sem login
    assert chamar(client, segredo=None).status_code == 401
    assert chamar(client, segredo='errado').status_code == 401
    assert ambiente == []


def test_rota_nao_exige_login_e_envia_resumo(ambiente):
    c = Cenario()
    acolitos, coroinhas = c.elenco()
    c.missa_completa(amanha(19), acolitos + coroinhas, descricao='Sábado Matriz')
    client = app_module.app.test_client()  # sem login

    resposta = chamar(client)

    assert resposta.status_code == 200
    assert resposta.get_json() == {'enviado': True, 'missas': 1, 'destinatarios': 2}
    assunto, texto, config = ambiente[0]
    assert 'Escala de amanhã' in assunto and '(atenção)' not in assunto
    assert '19h00 · Sábado Matriz (Tradicional)' in texto
    assert 'Tudo certo' in texto
    assert config['destinatarios'] == ['a@example.com', 'b@example.com']


def test_mostra_vagas_em_aberto_e_conflitos(ambiente):
    c = Cenario()
    acolitos, coroinhas = c.elenco()
    quando = amanha(8)
    c.missa_completa(quando, acolitos + coroinhas[:4])   # última função sem ninguém
    c.restricao(coroinhas[0], quando, 'Horário', horario='08:00')
    client = app_module.app.test_client()

    chamar(client)

    assunto, texto, _ = ambiente[0]
    assert '(atenção)' in assunto
    assert 'Bacia/Lavabo: EM ABERTO' in texto
    assert 'CONFLITO: restrição às 08h00' in texto
    assert '1 vaga(s) em aberto' in texto and '1 conflito(s)' in texto


def test_sem_missas_amanha_nao_envia(ambiente):
    c = Cenario()
    acolitos, coroinhas = c.elenco()
    c.missa_completa(amanha(19) + timedelta(days=3), acolitos + coroinhas)
    resposta = chamar(app_module.app.test_client())
    assert resposta.get_json()['enviado'] is False
    assert ambiente == []


def test_previa_mostra_texto_sem_enviar(ambiente):
    c = Cenario()
    acolitos, coroinhas = c.elenco()
    c.missa(amanha(10), descricao='Domingo Capela')
    resposta = chamar(app_module.app.test_client(), previa='1')
    corpo = resposta.get_data(as_text=True)
    assert resposta.status_code == 200
    assert 'Domingo Capela' in corpo and 'Escala ainda não gerada' in corpo
    assert ambiente == []


def test_sem_configuracao_de_email_responde_503(ambiente, monkeypatch):
    monkeypatch.delenv('EMAIL_SENHA_APP')
    c = Cenario()
    acolitos, coroinhas = c.elenco()
    c.missa_completa(amanha(19), acolitos + coroinhas)
    assert chamar(app_module.app.test_client()).status_code == 503
    assert ambiente == []


def test_config_email_le_variaveis(monkeypatch):
    for nome in ['EMAIL_REMETENTE', 'EMAIL_SENHA_APP', 'EMAIL_DESTINATARIOS', 'EMAIL_SMTP_HOST', 'EMAIL_SMTP_PORTA']:
        monkeypatch.delenv(nome, raising=False)
    assert lembretes.config_email() is None
    monkeypatch.setenv('EMAIL_REMETENTE', 'p@example.com')
    monkeypatch.setenv('EMAIL_SENHA_APP', 's')
    monkeypatch.setenv('EMAIL_DESTINATARIOS', 'x@example.com,,y@example.com ')
    config = lembretes.config_email()
    assert config['host'] == 'smtp.gmail.com' and config['porta'] == 465
    assert config['destinatarios'] == ['x@example.com', 'y@example.com']
