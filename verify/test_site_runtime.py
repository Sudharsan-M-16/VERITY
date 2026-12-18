"""Offline assertions for the persistent site's operations. No Docker changes."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import errno
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import site_runtime as ops
import site_config as config
import site_check
import site_queue


class SiteRuntimeTest(unittest.TestCase):
    def setUp(self):
        self.root = Path('/home/fixture/verity-tree')
        self.runtime = ops.Runtime(self.root, {'project':'verity-tree','port':59000})

    def test_fresh_v2_provision_bounds_admission_and_preserves_existing_sites(self):
        from scripts import site as cli
        for revision in (config.V2, config.V21, config.CURRENT):
            with self.subTest(revision=revision), TemporaryDirectory() as folder:
                root = Path(folder)
                (root/'secrets').mkdir()
                (root/'secrets/people.json').write_text(json.dumps([
                    dict(subject='00000000-0000-0000-0000-000000000001',role='AUDITOR')]))
                runtime = Mock(root=root,issuer='https://fixture')
                runtime.sql.return_value = '1'
                cli.provision(runtime, revision)
                sql = runtime.sql.call_args.args[0]
                if revision in config.V2_REVISIONS:
                    self.assertIn('configure_queue_limit(NULL,256,128)',sql)
                    self.assertIn('configure_queue_limit(t.tenant_id,64,32)',sql)
                    self.assertIn('WHERE NOT EXISTS',sql)
                else:
                    self.assertNotIn('configure_queue_limit',sql)
                self.assertTrue((root/'initialized').exists())
                self.assertLess(sql.index('BEGIN;'), sql.index('COMMIT;'))

    def test_managed_starts_protect_only_future_tenants_and_warn_on_unbounded_scopes(self):
        from scripts import site as cli
        for action, revision, coverage, expected in (
                ('start', config.V2, 'f|2', 'unbounded for 2 tenants'),
                ('upgrade', config.V21, 'f|0', 'shared limit is off'),
                ('restart', config.V21, 't|1', 'for 1 tenant depends on the shared limit'),
                ('restart', config.V2, 't|0', '')):
            with self.subTest(action=action, coverage=coverage), TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root/'initialized').touch()
                runtime = Mock(root=root)
                runtime.sql.side_effect = lambda query: ('f' if 'projection_refreshes' in query else
                                                          coverage if 'SELECT EXISTS' in query else '')
                errors = StringIO()
                with redirect_stderr(errors), redirect_stdout(StringIO()):
                    cli.start(runtime, dict(revision=revision), {}, action)
                queries = [call.args[0] for call in runtime.sql.call_args_list]
                self.assertIn('AFTER INSERT ON public.tenants', queries[0])
                self.assertNotIn('configure_queue_limit', ''.join(queries))
                self.assertEqual(bool(errors.getvalue()), bool(expected))
                self.assertIn(expected, errors.getvalue())
                runtime.arm.assert_called_once()

    def test_queue_reads_cannot_alter_policy_and_invalid_scopes_never_reach_the_database(self):
        runtime = Mock()
        for action, arg in [('queue', 'global:50:10'), ('queue-limit', None),
                            ('queue-limit', 'tenant=merchant:0:1'), ('queue-limit', 'global:500:500'),
                            ('queue-limit', 'tenant=:8:1'), ('queue-limit', 'global:1000001:1'),
                            ('queue-limit', 'global:-1:0'), ('queue', 'tenant=two merchants')]:
            with self.subTest(action=action, value=arg), self.assertRaises(RuntimeError):
                site_queue.report(runtime, action, arg)
        runtime.sql.assert_not_called()
        runtime.sql.return_value = '{"scope":"global","queued":0}'
        self.assertEqual(0, site_queue.report(runtime, 'queue', None)[0]['queued'])
        query = runtime.sql.call_args.args[0]
        self.assertIn('BEGIN READ ONLY', query)
        self.assertNotIn('configure_queue_limit', query)
        with self.assertRaisesRegex(RuntimeError, 'Unknown tenant'):
            site_queue.report(runtime, 'queue', 'tenant=missing')

    def test_queue_updates_are_scoped_and_checked_against_observed_policy(self):
        runtime = Mock()
        runtime.sql.return_value = '{"scope":"global"}\n{"scope":"selected tenant","stopAt":32,"resumeAt":8}'
        self.assertEqual(2,len(site_queue.report(runtime,'queue-limit','tenant=demo-merchant-01:32:8')))
        self.assertIn("configure_queue_limit('demo-merchant-01',32,8)",runtime.sql.call_args.args[0])
        with self.assertRaisesRegex(RuntimeError, 'differs'):
            site_queue.report(runtime,'queue-limit','tenant=demo-merchant-01:32:7')
        runtime.sql.return_value = '{"scope":"global","stopAt":0,"resumeAt":0}'
        site_queue.report(runtime,'queue-limit','global:0:0')
        self.assertIn('configure_queue_limit(NULL,0,0)',runtime.sql.call_args.args[0])

    def test_adjacent_releases_select_explicit_application_and_keep_infrastructure(self):
        from scripts import site as cli
        for old, new in ((config.LEGACY,config.OLD),(config.OLD,config.CURRENT)):
            self.assertEqual(cli.target('upgrade',old),new)
            self.assertEqual(cli.target('rollback',new),old)
            self.assertNotEqual(config.APPS[old],config.APPS[new])
            before, after = (config.profile(self.root,59000,rev,60,False) for rev in (old,new))
            for name in ('api','peer','worker','migrate'):
                self.assertEqual(before['services'][name]['image'],config.APPS[old])
                self.assertEqual(after['services'][name]['image'],config.APPS[new])
                before['services'][name]['image'] = config.APPS[new]
            self.assertEqual(before,after)
        with self.assertRaises(KeyError):
            cli.target('upgrade','0'*40)

    def test_v21_pins_service_updates_through_rollback_without_retargeting_v2(self):
        from scripts import site as cli
        legacy = config.profile(self.root,59000,config.V2,60,False)['services']
        self.assertEqual(legacy['db']['image'],config.IMAGES['db'])
        self.assertEqual(legacy['idp']['image'],config.KC)
        updated = config.profile(self.root,59000,config.V21,60,True)['services']
        self.assertEqual(updated['db']['image'],(config.REPO/'docs/v21/postgres/postgres.id').read_text().strip())
        self.assertEqual(updated['identitydb']['image'],updated['db']['image'])
        self.assertNotEqual(updated['db']['image'],legacy['db']['image'])
        self.assertRegex(updated['idp']['image'],r'^quay\.io/keycloak/keycloak:26\.8\.3@sha256:[0-9a-f]{64}$')
        with TemporaryDirectory() as tmp, patch.object(cli,'validate_material'), \
             patch.object(cli,'verify_release'), patch.object(cli,'start') as start, \
             patch.object(cli.site_backup,'backup') as backup, redirect_stdout(StringIO()):
            root = Path(tmp)
            (root/'initialized').touch()
            runtime = Mock(root=root,project='verity-tree')
            old = dict(port=59000,subnet=60,project=runtime.project,revision=config.V2)
            ops.atomic(root/'site.json',old)
            def snapshot(folder, project):
                self.assertEqual(json.loads((folder/'site.json').read_bytes()),old)
                return 'verified'
            backup.side_effect = snapshot
            cli.execute(runtime,old.copy(),SimpleNamespace(action='upgrade',value=config.V21))
            backup.assert_called_once()
            selected = json.loads((root/'site.json').read_bytes())
            self.assertEqual(selected,dict(old,revision=config.V21,platform='v21'))
            cli.execute(runtime,selected,SimpleNamespace(action='rollback',value=config.V2))
            self.assertEqual(start.call_count,2)
            for call,rev in zip(start.call_args_list,(config.V21,config.V2)):
                services = call.args[2]['services']
                self.assertEqual(services['api']['image'],config.APPS[rev])
                for name in ('db','identitydb','idp'):
                    self.assertEqual(services[name]['image'],updated[name]['image'])
            self.assertEqual(selected,dict(old,platform='v21'))
            with self.assertRaisesRegex(ValueError,'platform'):
                config.profile(root,59000,config.V2,60,False,platform='unknown')

    def test_bootstrap_removed_and_mounts_separated(self):
        def services(bootstrap):
            return config.profile(self.root,59000,config.CURRENT,60,bootstrap)['services']
        temporary = services(True)['idp']
        regular = services(False)
        self.assertIn('--import-realm',str(temporary['command']))
        self.assertNotIn('--import-realm',str(regular['idp']['command']))
        for mount in ('/adminpass','/data/import'):
            self.assertNotIn(mount,str(regular['idp']['volumes']))
        self.assertEqual(set(regular['db']['networks']),{'finance'})
        self.assertEqual(set(regular['identitydb']['networks']),{'identity'})
        self.assertNotIn('finance',regular['idp']['networks'])
        self.assertNotIn('identity',regular['worker']['networks'])
        for name,service in regular.items():
            self.assertEqual(service['pull_policy'],'never')
            self.assertRegex(service['image'],r'sha256:[0-9a-f]{64}$')
            self.assertEqual(bool(service.get('ports')),name in ('api','peer','idp','grafana'))
            for port in service.get('ports',[]):
                self.assertTrue(port.startswith('127.0.0.1:'))
        self.assertNotIn('/api:',str(regular['worker']['volumes']))
        self.assertTrue(all(service['restart']=='no' for service in regular.values()))
        client = config.realm(59000,[])['clients'][0]
        self.assertFalse(client['fullScopeAllowed'])
        self.assertEqual(client['redirectUris'],['https://127.0.0.1:59000/login/oauth2/code/operator'])

    def test_v2_pins_forward_before_migrating_after_a_verified_backup(self):
        from scripts import site as cli
        self.assertEqual(cli.target('upgrade',config.CURRENT),config.V2)
        self.assertEqual(cli.target('upgrade',config.V2),config.V21)
        self.assertEqual(cli.target('rollback',config.V21),config.V2)
        self.assertIsNone(cli.target('upgrade',config.V21))
        self.assertIsNone(cli.target('rollback',config.V2))
        with TemporaryDirectory() as tmp, patch.object(cli,'validate_material'), \
             patch.object(cli,'verify_release'), patch.object(cli.site_backup,'backup') as backup:
            root = Path(tmp)
            (root/'initialized').touch()
            runtime = Mock(root=root,project='verity-tree')
            old = dict(port=59000,subnet=60,project=runtime.project,revision=config.CURRENT)
            ops.atomic(root/'site.json',old)
            params = SimpleNamespace(action='upgrade',value=config.V2)
            def snapshot(folder, project):
                runtime.stop.assert_called_once_with('api','peer','worker','idp')
                self.assertEqual(json.loads((folder/'site.json').read_bytes()),old)
                runtime.write.assert_not_called()
                self.assertEqual(project,runtime.project)
                return 'verified'
            backup.side_effect = snapshot
            runtime.write.side_effect = RuntimeError('interrupted')
            with self.assertRaisesRegex(RuntimeError,'interrupted'), redirect_stdout(StringIO()):
                cli.execute(runtime,old.copy(),params)
            backup.assert_called_once()
            selected = json.loads((root/'site.json').read_bytes())
            self.assertEqual(selected,dict(old,revision=config.V2))
            for service in ('api','peer','worker','migrate'):
                self.assertEqual(runtime.write.call_args.args[0]['services'][service]['image'],config.APPS[config.V2])
            runtime.reset_mock()
            for value in (None, config.CURRENT):
                with self.assertRaisesRegex(RuntimeError,'rollback'):
                    cli.execute(runtime,selected,SimpleNamespace(action='rollback',value=value))
            runtime.disarm.assert_not_called()
            runtime.stop.assert_not_called()
            runtime.write.assert_not_called()

    def test_v2_selection_is_explicit_and_cannot_replace_an_install(self):
        from scripts import site as cli
        args = SimpleNamespace(port=59000,subnet=60,certificates=None,value='f474653')
        with TemporaryDirectory() as tmp, patch.object(cli,'fresh') as preflight, \
             patch.object(cli,'verify_release') as signed, patch.object(cli,'initialize') as prepare, \
             patch.object(cli,'inventory',return_value={}):
            root = Path(tmp)/'verity-tree'
            with self.assertRaisesRegex(RuntimeError,'full'):
                cli.install(root,args)
            preflight.assert_not_called()
            args.value = config.V2
            cli.install(root,args)
            state = json.loads((root/'site.json').read_bytes())
            self.assertEqual(state['revision'],config.V2)
            self.assertEqual(signed.call_args.args[0],config.V2)
            args.action,args.value = 'install',config.CURRENT
            with self.assertRaisesRegex(RuntimeError,'Already installed'):
                cli.execute(Mock(root=root,project=root.name),state,args)
            prepare.assert_called_once()

    def test_dispute_sample_refuses_out_of_order_steps_and_modified_evidence(self):
        from site_dispute import sample
        opening, expected = sample('open',config.CURRENT,[])
        self.assertEqual(expected['payments']['PAY-105']['excessDebitMinor'],100000)
        self.assertEqual(sample('open',config.V2,opening), (opening,expected))
        with self.assertRaisesRegex(RuntimeError,'occupied'):
            sample('open',config.V2,[dict(opening[0],amountMinor=42000)])
        with self.assertRaisesRegex(RuntimeError,'previous'):
            sample('resolve',config.V2,opening)
        with self.assertRaisesRegex(RuntimeError,'opening'):
            sample('partial',config.CURRENT,opening)
        partial, expected = sample('partial',config.V2,opening)
        self.assertEqual(expected['payments']['PAY-105']['excessDebitMinor'],1)
        with self.assertRaisesRegex(RuntimeError,'advanced'):
            sample('open',config.V2,partial)
        final, expected = sample('resolve',config.V2,partial)
        self.assertEqual(expected['payments']['PAY-105']['excessDebitMinor'],0)
        self.assertEqual(len(expected['journals']),6)
        self.assertEqual(sample('resolve',config.V2,final),(final,expected))

    def test_queue_drill_never_holds_a_review_on_a_busy_or_unprepared_site(self):
        import site_pressure
        with patch.object(site_pressure,'report') as read, patch.object(site_pressure,'connection') as connect, \
             patch.dict(site_pressure.os.environ,{'VERITY_TRUST_STORE':'unused'}):
            with self.assertRaisesRegex(RuntimeError,'isolated'):
                site_pressure.exercise(self.runtime)
            read.assert_not_called()
            site_pressure.os.environ['VERITY_TRUST_STORE'] = str(Path.home()/'.local/share/verity-v2-f474653')
            shared, tenant = dict(queued=0,waiting=0,stopAt=20), dict(stopAt=4,resumeAt=1)
            for change in [dict(queued=1),dict(waiting=1),dict(stopAt=4)]:
                read.return_value = [dict(shared,**change),tenant]
                with self.assertRaisesRegex(RuntimeError,'quiet site'):
                    site_pressure.exercise(self.runtime)
            read.return_value = [shared,dict(tenant,stopAt=0)]
            with self.assertRaisesRegex(RuntimeError,'quiet site'):
                site_pressure.exercise(self.runtime)
            connect.assert_not_called()
            read.return_value = [shared,tenant]
            connect.return_value = (Mock(return_value=['1']),None,None)
            with self.assertRaisesRegex(RuntimeError,'already exists'):
                site_pressure.exercise(self.runtime)

    def test_signed_retry_keeps_the_document_renews_the_nonce_and_waits_past_the_minimum(self):
        import site_finance as finance
        event = {'source':'PROCESSOR', 'sourceEventId':'retry-1'}
        producers = {'PROCESSOR': ('lab', b'synthetic')}
        busy = Mock(status=429)
        busy.read.return_value = b'{"code":"QUEUE_PRESSURE","correlationId":"00000000-0000-4000-8000-000000000001"}'
        busy.getheader.return_value = '2'
        accepted, duplicate = Mock(status=202), Mock(status=200)
        accepted.read.return_value = duplicate.read.return_value = b'{"eventId":"00000000-0000-4000-8000-000000000002"}'
        with patch.object(finance,'HTTPSConnection') as make, patch.object(finance.time,'sleep') as wait:
            conn = make.return_value
            conn.getresponse.side_effect = [busy, busy, accepted, duplicate]
            with patch.object(finance.secrets, 'randbelow', side_effect=[0, 499]):
                ids, _, counts = finance.admit(1, None, producers, lambda _: ['1'], [event])
            self.assertEqual(ids,['00000000-0000-4000-8000-000000000002'])
            self.assertEqual(counts['pressureRetries'],2)
            self.assertEqual([call.args[0] for call in wait.call_args_list], [2.001, 2.5])
            calls = conn.request.call_args_list
            self.assertEqual(len({call.args[2] for call in calls}),1)
            self.assertEqual(len({call.args[3]['X-Verity-Nonce'] for call in calls}),4)
            self.assertEqual(len({call.args[3]['X-Verity-Signature'] for call in calls}),4)
            wait.reset_mock()
            conn.getresponse.side_effect = [Mock(status=503)]
            with self.assertRaisesRegex(RuntimeError,'HTTP 503'):
                finance.admit(1, None, producers, lambda _: ['1'], [event])
            wait.assert_not_called()
            conn.getresponse.side_effect = [busy] * 6
            with self.assertRaises(finance.QueuePressure):
                finance.admit(1, None, producers, lambda _: ['1'], [event])
            self.assertEqual(wait.call_count,5)

    def test_signed_queue_pressure_requires_the_exact_retry_contract(self):
        from site_finance import QueuePressure
        response = Mock()
        response.read.return_value = b'{"code":"QUEUE_PRESSURE","correlationId":"00000000-0000-4000-8000-000000000001"}'
        response.getheader.return_value = '2'
        self.assertIn('HTTP 429',str(QueuePressure(response)))
        response.getheader.assert_called_with('Retry-After')
        response.getheader.return_value = None
        with self.assertRaisesRegex(RuntimeError,'Unexpected admission'):
            QueuePressure(response)
        response.getheader.return_value = '2'
        response.read.return_value = b'{"code":"OTHER"}'
        with self.assertRaisesRegex(RuntimeError,'Unexpected admission'):
            QueuePressure(response)

    def test_v2_readiness_requires_live_backlog_and_contention_on_both_peers(self):
        names = ('verity_queue_oldest_pending_seconds','verity_queue_lock_deferred')
        panel = {'targets':[{'expr':m} for m in names]}
        dashboard = {'dashboard':{'panels':[panel]*8}}
        samples = [dict(metric=dict(instance=name)) for name in ('api:8080','peer:8080','idp:9000')]
        for missing in names:
            def data(root,port,expr):
                if expr=='up == 1':
                    return samples
                return samples[:1 if expr.startswith(missing) else 2]
            with patch.object(site_check,'grafana',return_value=dashboard), patch.object(site_check,'query',data):
                with self.assertRaisesRegex(RuntimeError,missing):
                    site_check.monitor(self.root,59000,v2=True)

    def test_failed_v2_snapshot_cannot_change_the_selected_build(self):
        from scripts import site as cli
        with TemporaryDirectory() as tmp, patch.object(cli,'validate_material'), \
             patch.object(cli,'verify_release'), patch.object(cli.site_backup,'backup',side_effect=RuntimeError('unverified')):
            root = Path(tmp)
            (root/'initialized').touch()
            runtime = Mock(root=root,project='verity-tree')
            old = dict(port=59000,subnet=60,project=runtime.project,revision=config.CURRENT)
            ops.atomic(root/'site.json',old)
            with self.assertRaisesRegex(RuntimeError,'unverified'):
                cli.execute(runtime,old.copy(),SimpleNamespace(action='upgrade',value=config.V2))
            self.assertEqual(json.loads((root/'site.json').read_bytes()),old)
            runtime.write.assert_not_called()
            runtime.compose.assert_not_called()

    def test_v2_does_not_open_the_apis_while_old_payment_projections_are_pending(self):
        from scripts import site as cli
        with TemporaryDirectory() as tmp, patch.object(cli.time,'sleep'):
            root = Path(tmp)
            (root/'initialized').touch()
            runtime = Mock(root=root)
            runtime.sql.side_effect = lambda query: 't' if 'projection_refreshes' in query else 't|0'
            with self.assertRaisesRegex(RuntimeError,'refresh'), redirect_stdout(StringIO()):
                cli.start(runtime,dict(revision=config.V2),{},'start')
            services = {arg for call in runtime.compose.call_args_list for arg in call.args}
            self.assertIn('worker',services)
            self.assertFalse(services.intersection({'api','peer'}))
            runtime.arm.assert_not_called()

    def test_disarm_before_stopping_writers_and_then_storage(self):
        events = []
        def docker(*args):
            events.append(args)
            if args[1]=='inspect':
                return json.dumps([dict(State={'Running':False},HostConfig={'RestartPolicy':{'Name':'no'}})])
        active = {'db':{'Id':'storage'},'api':{'Id':'writer'}}
        with patch.object(self.runtime,'containers',return_value=active), \
             patch.object(self.runtime,'compose',side_effect=lambda *a: events.append(a)), \
             patch.object(ops,'run',side_effect=docker), redirect_stdout(StringIO()):
            self.runtime.stop()
        self.assertEqual(events,[('docker','update','--restart=no','storage','writer'),
                                 ('stop','-t','45','api'),('stop','-t','45','db'),
                                 ('docker','inspect','storage','writer')])

    def test_status_counts_lowercase_and_database_severity_without_echoing_log_content(self):
        from scripts import site as cli
        source = {
            'grafana': 'logger=fixture level=error msg=private-text\nlevel=info msg="error counter"',
            'db': '12:00:00 [10] ERROR: private-text\n12:00:00 WARNING: private-text',
            'api': '2026-01-01T00:00:00Z  INFO 1 --- private-text\n    exception payload',
        }
        runtime = Mock(project='verity-tree',root=self.root)
        runtime.containers.return_value = {name:{} for name in source}
        def logs(*args):
            self.assertIn('--no-log-prefix',args)
            self.assertEqual(args[args.index('--tail')+1],'100')
            return source[args[-1]]
        runtime.compose.side_effect = logs
        output = StringIO()
        with redirect_stdout(output):
            cli.observe(runtime,'logs',dict(revision=config.CURRENT,port=59000,subnet=60))
        levels = json.loads(output.getvalue())
        self.assertEqual(levels['grafana']['ERROR'],1)
        self.assertEqual(levels['grafana']['INFO'],1)
        self.assertEqual(levels['db']['ERROR'],1)
        self.assertEqual(levels['db']['WARN'],1)
        self.assertEqual(levels['api']['OTHER'],1)
        self.assertNotIn('private-text',output.getvalue())
        self.assertNotIn('payload',output.getvalue())

    def test_retry_only_the_failed_member_with_both_databases_ready(self):
        names = config.profile(self.root,59000,config.CURRENT,60,False)['services']
        expected = {n:'container-'+n for n in names}
        members = {n:dict(Id=cid, State=dict(Running=n!='migrate',ExitCode=0,
                                            Health={'Status':'healthy'})) for n,cid in expected.items()}
        worker = members['worker']['State']
        worker.update(Running=False, Status='exited', OOMKilled=False, ExitCode=143)
        self.assertEqual(ops.retry_candidates(members,expected,{}),['worker'])
        with self.assertRaisesRegex(RuntimeError,'Retry limit'):
            ops.retry_candidates(members,expected,{'container-worker':3})
        with self.assertRaisesRegex(RuntimeError,'containers changed'):
            ops.retry_candidates(members,{**expected,'worker':'replacement'}, {})
        worker['OOMKilled']=True
        with self.assertRaisesRegex(RuntimeError,'operator inspection'):
            ops.retry_candidates(members,expected,{})
        worker['OOMKilled']=False
        for storage in ('db','identitydb'):
            members[storage]['State']['Running']=False
            with self.assertRaisesRegex(RuntimeError,'Storage is not ready'):
                ops.retry_candidates(members,expected,{})
            members[storage]['State']['Running']=True

    def test_never_touch_mislabelled_container(self):
        row = dict(Id='other',Name='/verity-tree-db-1',
                   Config={'Labels':{'com.docker.compose.project':'verity-other',
                                     'com.docker.compose.service':'db'}})
        with patch.object(self.runtime,'compose',return_value='other'), \
             patch.object(ops,'run',return_value=json.dumps([row])) as invoke:
            with self.assertRaisesRegex(RuntimeError,'Unexpected site member'):
                self.runtime.stop()
            invoke.assert_called_once_with('docker','inspect','other')

    def test_preflight_detects_partial_network_overlap_before_binding(self):
        with patch.object(ops,'run',side_effect=['fake','[{"Subnet":"10.111.90.128/25"}]']), \
             patch.object(ops.socket,'socket') as sock:
            with self.assertRaisesRegex(RuntimeError,'overlaps'):
                ops.available(['10.111.90.0/24'],[59000])
            sock.assert_not_called()

    def test_recovery_waits_for_released_ports_but_never_reuses_busy_ones(self):
        busy = OSError(errno.EADDRINUSE, 'in use')
        with patch.object(ops,'run',return_value=''), patch.object(ops.socket,'socket') as sock, \
             patch.object(ops.time,'sleep') as delay, patch.object(ops.time,'monotonic') as clock, \
             redirect_stdout(StringIO()):
            bind = sock.return_value.__enter__.return_value.bind
            clock.side_effect = [0,1]
            bind.side_effect = [None,busy,None,None]
            ops.available([], [59000,59001], wait_seconds=65)
            self.assertEqual([c.args[0][1] for c in bind.call_args_list],[59000,59001,59000,59001])
            delay.assert_called_once()
            delay.reset_mock()
            clock.side_effect = [0,65]
            bind.side_effect = busy
            with self.assertRaisesRegex(RuntimeError, '59000 unavailable'):
                ops.available([], [59000], wait_seconds=65)
            clock.side_effect = [0]
            bind.side_effect = OSError(errno.EACCES, 'denied')
            with self.assertRaisesRegex(RuntimeError, '59000 unavailable'):
                ops.available([], [59000], wait_seconds=65)
            delay.assert_not_called()

    def test_failed_signature_ends_preparation(self):
        with patch.object(ops.subprocess,'run') as signing, patch.object(ops,'run') as invoke:
            signing.return_value.returncode = 1
            with self.assertRaisesRegex(RuntimeError,'Release verification failed'):
                ops.verify_release(config.CURRENT,{'services':{}})
            invoke.assert_not_called()

    def test_rejected_maintenance_keeps_previously_healthy_members_supervised(self):
        from scripts import site as cli
        with TemporaryDirectory() as tmp, patch.object(cli,'validate_material'), \
             patch.object(cli,'verify_release'), patch.object(cli,'tls',side_effect=RuntimeError('Rejected TLS')):
            root = Path(tmp)
            (root/'initialized').touch()
            (root/'secrets/api').mkdir(parents=True)
            (root/'secrets/tls').mkdir()
            runtime = Mock(root=root,project='verity-tree')
            runtime.sql.return_value = '1'
            state = dict(port=59000,subnet=60,revision=config.CURRENT)
            for action,reason in [('rotate-tls','Rejected TLS'),('rotate-wrap','rewrap')]:
                with self.assertRaisesRegex(RuntimeError,reason):
                    cli.execute(runtime,state,SimpleNamespace(action=action,value=None))
                runtime.stop.assert_not_called()
                runtime.disarm.assert_not_called()
                runtime.compose.assert_not_called()
                self.assertTrue((root/'secrets/tls').is_dir())

    def test_failed_install_retains_attempt_without_claiming_a_usable_site_name(self):
        from scripts import site as cli
        args = SimpleNamespace(port=59000,subnet=60,certificates=None)
        with TemporaryDirectory() as tmp, patch.object(cli,'fresh'), patch.object(cli,'verify_release'), \
             patch.object(cli,'initialize',side_effect=RuntimeError('Rejected TLS')) as prepare:
            root = Path(tmp)/'verity-tree'
            with redirect_stderr(StringIO()), self.assertRaisesRegex(RuntimeError,'Rejected TLS'):
                cli.install(root,args)
            self.assertFalse(root.exists())
            self.assertEqual(len(list(Path(tmp).glob('.verity-tree-incomplete-*'))),1)
            root.mkdir()
            (root/'owner').write_text('preserved')
            with self.assertRaises(FileExistsError):
                cli.install(root,args)
            prepare.assert_called_once()
            self.assertEqual((root/'owner').read_text(),'preserved')

    def test_monitoring_query_uses_the_original_timestamp_and_rejects_changed_samples(self):
        jobs = ['api:8080','peer:8080','idp:9000']
        frames = [{'schema':{'fields':[{}, {'labels':{'instance':name}}]},
                   'data':{'values':[[60000],[55.1+i]]}} for i,name in enumerate(jobs)]
        result = {'results':{'A':{'status':200,'frames':frames}}}
        with TemporaryDirectory() as temp, patch.object(site_check,'grafana',return_value=result) as fetch, \
                patch.object(site_check.time,'time',return_value=60), redirect_stdout(StringIO()):
            site_check.history(Path(temp),59000,{})
            self.assertEqual(fetch.call_args.args[-1]['queries'][0]['expr'],'timestamp(up) and (up == 1)')
            site_check.history(Path(temp),59000,{},'60')
            frames[2]['data']['values'][1]=[55.0]
            with self.assertRaisesRegex(RuntimeError,'Scrape history changed'):
                site_check.history(Path(temp),59000,{},'60')
            result['results']['A']['frames']=[{'schema':{'fields':[]},'data':{'values':[]}}]
            self.assertEqual(site_check.query(Path(temp),59000,'ALERTS'),[])
