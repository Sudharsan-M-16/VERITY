"""Run the existing INR governance examples using the persistent site's normal clients."""
from contextlib import ExitStack
import json
import ssl
from urllib.error import HTTPError
from uuid import uuid4

from site_check import login, require
from site_finance import keys, submit
from scripts import demo_adjustment, demo_recommendations


def exercise(root, port):
    base = f'https://127.0.0.1:{port}'
    folder = root/'secrets'
    actors = json.loads((folder/'people.json').read_bytes())
    producers = keys((folder/'api/VERITY_SIGNING_KEYS').read_text())
    context = ssl.create_default_context(cafile=str(folder/'ca.crt'))
    with ExitStack() as stack:
        sessions = {}
        for actor in actors[1:4]:
            fetch, identity, logout = login(root, port, actor)
            sessions[actor['role'].lower()] = (fetch, identity)
            stack.callback(logout)

        def call(url, role, path, body=None, expected=200):
            require(url == base, 'Unexpected site')
            if role == 'ingestor':
                require(path == 'events', 'Only signed single receipts are supported')
                status, receipt = submit(port,context,producers[body['source']],body)
                require(status == expected, 'Unexpected admission status')
                return {'eventId': receipt}
            fetch, identity = sessions[role]
            headers = {'X-CSRF-TOKEN':identity['csrfToken'], 'Content-Type':'application/json'}
            try:
                response = fetch(base+'/api/v1/'+path,body,headers if body is not None else None)
            except HTTPError as exc:
                require(exc.code == expected, f'Unexpected {role} workflow result HTTP {exc.code}')
                return None
            require(expected == 200, 'Expected the competing or stale decision to be declined')
            return json.loads(response)

        pair = tuple(sessions[role][1]['username'] for role in ('analyst','reviewer'))
        ref, late, recommendation = demo_recommendations.run(base, call, pair)
        release = dict(releaseId=str(uuid4()), recommendationId=recommendation, evidenceId=late,
                       policyVersion=1, reason='Review late synthetic settlement')
        released = decision(call, base, ref, 'allocation-releases', release, 'releaseId', pair)
        require(released['releasedAt'] and released['recommendationId']==recommendation,
                'Release not linked to expected allocation')

        ref, bank, journal = demo_adjustment.run(base, call)
        reverse = dict(proposalId=str(uuid4()), originalJournalId=journal, evidenceId=bank,
                       policyVersion=1, reason='Restore the receivable pending further review')
        result = decision(call, base, ref, 'shortfall-reversals', reverse, 'proposalId', pair)
        require(result['draft']==reverse and result['reversingJournalId']
                and result['reversingJournalId']!=journal, 'Missing linked reversal')
        print('Verified separate operators, release, linked compensation and idempotent approvals')


def decision(call, base, ref, resource, draft, key, actors):
    path = f'payouts/{ref}/{resource}'
    proposed = call(base,'analyst',path,draft)
    require(proposed['maker']==actors[0] and proposed['reviewer'] is None, 'Incorrect proposal state')
    target = path+'/'+draft[key]
    body = dict(reason='Independent synthetic evidence review')
    result = call(base,'reviewer',target+'/approve',body)
    require((result['maker'],result['reviewer'])==actors, 'Unexpected approval identities')
    require(call(base,'reviewer',target+'/approve',body)==result, 'Approval retry changed the decision')
    require(call(base,'auditor',target)==result, 'Historical decision unavailable to auditor')
    return result
