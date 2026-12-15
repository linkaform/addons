# coding: utf-8
"""Push notifications de la app de Clave10 vía Expo.

- El token de Expo vive en la CouchDB del usuario (`clave_{user_id}`, doc
  `push_tokens`), no en LinkaForm: su tabla de Postgres es de la app de LKF,
  con un dispositivo por usuario, y compartir el login pisaría los tokens.
- El back solo hace POST a Expo; Firebase/APNs los maneja Expo.
- Primer uso: el pendiente de autorización de un pase de auto registro
  (`_notificar_autorizacion_auto_registro`) también avisa con un push a la
  persona visitada.
"""
import re
import time

import requests

EXPO_PUSH_URL = 'https://exp.host/--/api/v2/push/send'
EXPO_LOTE = 100
EXPO_TIMEOUT = 5  # corre dentro de la creación del pase: el visitante espera
PUSH_TOKENS_DOC = 'push_tokens'
TOKEN_RE = re.compile(r'^(ExponentPushToken|ExpoPushToken)\[[^\]]+\]$')


class PushMixin:
    """Se mezcla en Accesos; usa get_couch_user_db de Base."""

    def _push_tokens_doc(self, couch_db):
        return couch_db.get(PUSH_TOKENS_DOC) or {'_id': PUSH_TOKENS_DOC, 'tokens': []}

    def guardar_push_token(self, user_id, token, platform=''):
        """Guarda el token de Expo del dispositivo. La app lo manda en cada login:
        si ya existe solo se actualiza la fecha."""
        if not user_id:
            self.LKFException({'title': 'Advertencia', 'msg': 'Sin usuario de sesión.', 'status_code': 400})
        token = (token or '').strip()
        if not TOKEN_RE.match(token):
            self.LKFException({'title': 'Advertencia', 'msg': 'Token de Expo inválido.', 'status_code': 400})
        couch_db = self.get_couch_user_db(f'clave_{user_id}')
        doc = self._push_tokens_doc(couch_db)
        tokens = [t for t in doc.get('tokens', []) if t.get('token') != token]
        tokens.append({'token': token, 'platform': platform or '', 'updated_at': int(time.time())})
        doc['tokens'] = tokens
        couch_db.save(doc)
        return {'status_code': 200, 'msg': 'Token guardado.', 'tokens': len(tokens)}

    def borrar_push_token(self, user_id, token):
        """Quita el token del dispositivo (logout)."""
        if not user_id:
            self.LKFException({'title': 'Advertencia', 'msg': 'Sin usuario de sesión.', 'status_code': 400})
        couch_db = self.get_couch_user_db(f'clave_{user_id}')
        doc = couch_db.get(PUSH_TOKENS_DOC)
        if not doc:
            return {'status_code': 200, 'msg': 'Sin tokens.', 'tokens': 0}
        antes = len(doc.get('tokens', []))
        doc['tokens'] = [t for t in doc.get('tokens', []) if t.get('token') != token]
        if len(doc['tokens']) != antes:
            couch_db.save(doc)
        return {'status_code': 200, 'msg': 'Token borrado.', 'tokens': len(doc['tokens'])}

    def _quitar_tokens(self, user_id, tokens):
        try:
            couch_db = self.get_couch_user_db(f'clave_{user_id}')
            doc = couch_db.get(PUSH_TOKENS_DOC)
            if not doc:
                return
            doc['tokens'] = [t for t in doc.get('tokens', []) if t.get('token') not in tokens]
            couch_db.save(doc)
        except Exception as e:
            print(f'Warning: no se pudieron quitar tokens vencidos de {user_id}: {e}')

    def enviar_push(self, user_ids, title, body, data=None):
        """
        Manda un push a todos los tokens de los usuarios, en lotes de 100.
        Un ticket DeviceNotRegistered (app desinstalada) quita ese token.

        Nunca lanza: el push es un aviso y no debe tumbar lo que lo disparó.

        return:
            dict: {enviados, sin_token, errores}
        """
        resumen = {'enviados': 0, 'sin_token': [], 'errores': []}
        destinos = []  # (user_id, token)
        for uid in dict.fromkeys(str(u) for u in user_ids if u):
            try:
                doc = self.get_couch_user_db(f'clave_{uid}').get(PUSH_TOKENS_DOC) or {}
            except Exception as e:
                resumen['errores'].append({'user_id': uid, 'error': str(e)})
                continue
            tokens = [t.get('token') for t in doc.get('tokens', []) if t.get('token')]
            if not tokens:
                resumen['sin_token'].append(uid)
            destinos += [(uid, t) for t in tokens]
        if not destinos:
            return resumen

        headers = {'Accept': 'application/json', 'Content-Type': 'application/json'}
        access_token = (self.settings.config or {}).get('EXPO_ACCESS_TOKEN')
        if access_token:
            headers['Authorization'] = f'Bearer {access_token}'

        vencidos = {}
        for i in range(0, len(destinos), EXPO_LOTE):
            lote = destinos[i:i + EXPO_LOTE]
            mensajes = [{'to': t, 'title': title, 'body': body, 'data': data or {},
                         'sound': 'default', 'priority': 'high'} for _, t in lote]
            try:
                resp = requests.post(EXPO_PUSH_URL, json=mensajes, headers=headers, timeout=EXPO_TIMEOUT)
                cuerpo = resp.json() or {}
            except Exception as e:
                resumen['errores'].append({'error': f'Expo: {e}'})
                continue
            tickets = cuerpo.get('data')
            #---error de toda la solicitud (401 sin EXPO_ACCESS_TOKEN, 400 de payload): viene sin data
            if not isinstance(tickets, list):
                resumen['errores'].append({'error': f'Expo respondió {resp.status_code}: {cuerpo.get("errors")}'})
                continue
            for (uid, token), ticket in zip(lote, tickets):
                if not isinstance(ticket, dict):
                    resumen['errores'].append({'user_id': uid, 'error': f'Ticket inválido: {ticket}'})
                    continue
                if ticket.get('status') == 'ok':
                    resumen['enviados'] += 1
                    continue
                error = (ticket.get('details') or {}).get('error') or ticket.get('message')
                resumen['errores'].append({'user_id': uid, 'error': error})
                if error == 'DeviceNotRegistered':
                    vencidos.setdefault(uid, []).append(token)
        for uid, tokens in vencidos.items():
            self._quitar_tokens(uid, tokens)
        return resumen
