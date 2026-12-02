"""Preparation uses fake UDisks operations only; never format a test host disk."""
import copy
import os
import threading
from unittest import mock

from offlinewerk.errors import OfflineError
from offlinewerk.provisioning import DiskProvisioner, StorageLifecycle, UDisksAdapter, BLOCK, FILESYSTEM, PARTITION, PARTITION_TABLE
from test_storage import VolumeFixture


class PreparationTests(VolumeFixture):
    def setUp(self):
        super().setUp()
        base = {'size':2*1024**4,'model':'USB Backup','serial':'SERIAL-2222','wwn':None,'tran':'usb','rm':0,'ro':0,'fstype':None,'uuid':None,'mountpoints':[],'holders':[],'parent':None}
        self.disk = {**base,'path':'/dev/sdb','type':'disk','maj:min':'8:16','diskseq':'103'}
        self.snapshot = {'devices':[self.disk, {**base,'path':'/dev/sda','type':'disk','maj:min':'8:0','diskseq':'7','serial':'SYS-1111','tran':'sata'},
                                     {**base,'path':'/dev/sda1','type':'part','maj:min':'8:1','diskseq':None,'parent':'/dev/sda','mountpoints':['/'],'serial':None}],
                         'system_resolved':True,'system_devices':['/dev/sda1'],'swaps':[]}
        self.operations = []
        self.binding = {'object_path':'/org/freedesktop/UDisks2/block_devices/sdb','drive_path':'drive-2222','device_number':os.makedev(8,16),'size':self.disk['size'],'serial':self.disk['serial'],'wwn':None,'drive_id':'id-2222'}
        self.adapter = mock.Mock()
        self.adapter.inspect_disk.side_effect = lambda _:copy.deepcopy(self.binding)
        def prepare(plan,revalidate):
            revalidate()
            self.operations.append(('format',plan['device']['path']))
            return {'mount_path':str(self.mount),'filesystem_uuid':self.info['filesystem_uuid']}
        self.adapter.prepare.side_effect = prepare
        self.clock = 10.0
        self.provisioner = DiskProvisioner(scanner=lambda:copy.deepcopy(self.snapshot),adapter=self.adapter,
                                          clock=lambda:self.clock,registrar=lambda *args:self.storage)

    def test_preview_cancel_and_bad_confirmation_never_mutate(self):
        rows=self.provisioner.discover()['devices']
        self.assertTrue(next(x for x in rows if x['path']=='/dev/sdb')['eligible'])
        plan=self.provisioner.plan('/dev/sdb')
        self.assertTrue(plan['erases_all_data'])
        self.assert_code('confirmation_required',self.provisioner.execute,plan['plan_id'],'yes')
        self.assertTrue(self.provisioner.cancel(plan['plan_id'])['cancelled'])
        self.assert_code('plan_expired',self.provisioner.execute,plan['plan_id'],plan['confirmation'])
        self.assertEqual(self.operations,[])

    def test_system_swap_mounted_layered_readonly_and_unknown_ancestry_refuse(self):
        original=copy.deepcopy(self.snapshot)
        changes=[('system_disk',lambda:self.snapshot['system_devices'].append('/dev/sdb')),
                 ('system_disk',lambda:self.snapshot['swaps'].append('/dev/sdb')),
                 ('disk_busy',lambda:self.snapshot['devices'][0].update(mountpoints=['/media/busy'])),
                 ('disk_busy',lambda:self.snapshot['devices'][0].update(ro=1)),
                 ('disk_busy',lambda:self.snapshot['devices'][0].update(holders=['dm-0'])),
                 ('layered_device',lambda:self.snapshot['devices'][0].update(fstype='LVM2_member')),
                 ('system_disk_unresolved',lambda:self.snapshot.update(system_resolved=False)),
                 ('ambiguous_device',lambda:self.snapshot['devices'][0].update(serial='00000')),
                 ('ambiguous_device',lambda:self.snapshot['devices'][0].update(diskseq=None))]
        for code,change in changes:
            with self.subTest(code=code):
                self.snapshot=copy.deepcopy(original)
                change()
                self.assert_code(code,self.provisioner.plan,'/dev/sdb')
        self.assertEqual(self.operations,[])

    def test_changed_device_or_partitions_are_rejected_after_preview(self):
        for field,value in [('serial','OTHER-3333'),('diskseq','104'),('size',1024**4),('mountpoints',['/media/new'])]:
            original=copy.deepcopy(self.snapshot)
            plan=self.provisioner.plan('/dev/sdb')
            self.snapshot['devices'][0][field]=value
            with self.assertRaises(OfflineError):
                self.provisioner.execute(plan['plan_id'],plan['confirmation'])
            self.snapshot=original
        self.assertEqual(self.operations,[])

    def test_expiry_and_mutable_preview_do_not_change_server_plan(self):
        plan=self.provisioner.plan('/dev/sdb')
        self.clock+=301
        self.assert_code('plan_expired',self.provisioner.execute,plan['plan_id'],plan['confirmation'])
        plan=self.provisioner.plan('/dev/sdb')
        plan['device']['path']='/dev/sda'
        result=self.provisioner.execute(plan['plan_id'],plan['confirmation'])
        self.assertTrue(result['write_read_verified'])
        self.assertTrue(result['requires_host_binding'])
        self.assertEqual(self.operations,[('format','/dev/sdb')])
        self.assert_code('plan_expired',self.provisioner.execute,plan['plan_id'],plan['confirmation'])

    def test_authorization_failure_consumes_plan_without_retry(self):
        plan=self.provisioner.plan('/dev/sdb')
        self.adapter.prepare.side_effect=OfflineError('denied','udisks_failed')
        self.assert_code('udisks_failed',self.provisioner.execute,plan['plan_id'],plan['confirmation'])
        self.assert_code('plan_expired',self.provisioner.execute,plan['plan_id'],plan['confirmation'])
        self.assertEqual(self.operations,[])

    def test_concurrent_execution_and_late_cancel_are_refused(self):
        first=self.provisioner.plan('/dev/sdb')
        second=self.provisioner.plan('/dev/sdb')
        entered,release=threading.Event(),threading.Event()
        original=self.adapter.prepare.side_effect
        def held(*args):
            entered.set()
            release.wait(5)
            return original(*args)
        self.adapter.prepare.side_effect=held
        errors=[]
        def worker():
            try:self.provisioner.execute(first['plan_id'],first['confirmation'])
            except Exception as exc:errors.append(exc)
        thread=threading.Thread(target=worker)
        thread.start()
        try:
            self.assertTrue(entered.wait(2))
            self.assert_code('busy',self.provisioner.execute,second['plan_id'],second['confirmation'])
            self.assert_code('busy',self.provisioner.cancel,first['plan_id'])
        finally:
            release.set();thread.join(5)
        self.assertFalse(errors)

    def test_fixed_udisks_sequence_and_final_identity_guard(self):
        adapter=UDisksAdapter.__new__(UDisksAdapter)
        adapter.inspect_disk=mock.Mock(return_value=copy.deepcopy(self.binding))
        adapter._options=lambda **kwargs:kwargs
        partition='/org/freedesktop/UDisks2/block_devices/sdb1'
        adapter.objects=mock.Mock(return_value={partition:{PARTITION:{'Table':self.binding['object_path']},BLOCK:{'IdType':'ext4','IdUUID':'new-uuid'}}})
        calls=[]
        def call(path,interface,method,signature,values,**kwargs):
            calls.append((path,interface,method,signature,values,kwargs))
            return (partition,) if method=='CreatePartitionAndFormat' else (str(self.mount),) if method=='Mount' else ()
        adapter._call=call
        plan=self.provisioner.plan('/dev/sdb')
        result=adapter.prepare(plan,lambda:None)
        self.assertEqual([x[2] for x in calls],['Format','CreatePartitionAndFormat','Mount'])
        self.assertEqual(calls[0][4],('gpt',{}))
        self.assertEqual(calls[1][4][5],'ext4')
        self.assertEqual(calls[1][4][6],{'label':'OfflineWerk','take-ownership':True,'update-partition-type':True})
        self.assertEqual(result['filesystem_uuid'],'new-uuid')
        calls.clear()
        adapter.inspect_disk.return_value={**self.binding,'serial':'changed'}
        self.assert_code('device_changed',adapter.prepare,plan,lambda:None)
        self.assertFalse(calls)

    def test_eject_refuses_active_operation_and_nonforced_busy_is_reported(self):
        lifecycle=StorageLifecycle(self.storage,adapter=self.adapter)
        with self.storage.lock():
            self.assert_code('busy',lifecycle.eject)
        self.adapter.unmount.side_effect=OfflineError('busy','udisks_failed')
        with mock.patch('offlinewerk.provisioning.subprocess.run'):
            self.assert_code('udisks_failed',lifecycle.eject)
        self.adapter.unmount.assert_called_once_with(self.storage.filesystem_uuid,self.storage.mount_path)
        self.storage.validate()
