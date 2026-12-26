import time
from ask_sdk_core.skill_builder import SkillBuilder
from ask_sdk_core.dispatch_components import AbstractRequestHandler
from ask_sdk_core.utils import is_request_type, is_intent_name
from flask_ask_sdk.skill_adapter import SkillAdapter
import state

class LaunchRequestHandler(AbstractRequestHandler):
    def can_handle(self, handler_input):
        return is_request_type("LaunchRequest")(handler_input)

    def handle(self, handler_input):
        speech_text = "El Kraken ha despertado. ¿Qué deseas reproducir?"
        return handler_input.response_builder.speak(speech_text).set_should_end_session(False).response

class MusicaIntentHandler(AbstractRequestHandler):
    def can_handle(self, handler_input):
        return is_intent_name("MusicaIntent")(handler_input)

    def handle(self, handler_input):
        print(">>> COMANDO ALEXA: ACTUALIZANDO ORDEN...")
        
        state.LAST_ALEXA_COMMAND.update({
            'action': 'play_mix', 
            'target': 'smart_shuffle',
            'time': time.time()
        })
        
        speech_text = "Entendido, lanzando música aleatoria en Kraken."
        return handler_input.response_builder.speak(speech_text).response

def setup_alexa(app):
    sb = SkillBuilder()
    sb.add_request_handler(LaunchRequestHandler())
    sb.add_request_handler(MusicaIntentHandler())

    skill_adapter = SkillAdapter(
        skill=sb.create(), 
        skill_id=None, 
        app=app, 
        verifiers=[]
    )

    def _guarded_alexa_dispatch():
        import os
        from flask import request, jsonify
        is_direct_local = (
            not request.headers.get('CF-Connecting-IP')
            and not request.headers.get('X-Forwarded-For')
            and not request.headers.get('CF-Ray')
            and (request.remote_addr or '') in ('127.0.0.1', '::1', 'localhost')
        )
        if os.getenv('KRAKEN_ENABLE_ALEXA') != '1' and not is_direct_local:
            return jsonify({'error': 'Webhook de Alexa deshabilitado'}), 403
        return skill_adapter.dispatch_request()

    app.add_url_rule('/alexa', view_func=_guarded_alexa_dispatch, methods=['POST'])
    return skill_adapter
