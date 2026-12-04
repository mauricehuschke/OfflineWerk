"""Check production routing and read-only stream authentication for local 3D."""
import http.client
import json
import unittest
from PIL import Image

import test_platform_http
from offlinewerk.library import MediaLibrary


class SceneIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture=test_platform_http.PlatformHTTPTests('runTest')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def request(self,path,body=None,token=True,cookie=None,method=None):
        connection=http.client.HTTPConnection('127.0.0.1',self.fixture.server.server_address[1],timeout=5)
        headers={'X-Offlinewerk-Token':self.fixture.server.token} if token else {}
        if body is not None:headers['Content-Type']='application/json'
        if cookie:headers['Cookie']=cookie
        connection.request(method or ('POST' if body is not None else 'GET'),path,None if body is None else json.dumps(body),headers)
        response=connection.getresponse();data=response.read();result=(response.status,dict(response.getheaders()),data)
        connection.close();return result

    def test_fixed_scene_works_without_hdd_but_requires_local_session(self):
        self.fixture.missing=True
        self.assertEqual(self.request('/scene3d-view.js',token=False)[0],200)
        self.assertEqual(self.request('/api/3d/scenes',token=False)[0],403)
        code,headers,data=self.request('/api/3d/scenes?lang=de')
        self.assertEqual(code,200)
        self.assertEqual(len(json.loads(data)['scenes']),36)
        self.assertIn("script-src 'self'",headers['Content-Security-Policy'])

    def test_production_media_cookie_streams_only_the_bounded_panorama(self):
        self.fixture.request('/api/platform/migrate',{})
        file=self.fixture.storage.safe_path('library/pictures/local.png')
        Image.new('RGB',(64,32),(30,70,100)).save(file)
        row=MediaLibrary(self.fixture.storage).register('library/pictures/local.png')
        self.assertEqual(self.request('/api/3d/panorama',{'id':row['id']},token=False)[0],403)
        code,_,data=self.request('/api/3d/panorama',{'id':row['id']})
        self.assertEqual(code,200)
        info=json.loads(data);self.assertEqual((info['width'],info['height']),(64,32))
        stream='/stream/3d/'+row['id']
        self.assertEqual(self.request(stream,token=False)[0],403)
        code,headers,_=self.request('/api/media/session',{})
        cookie=headers['Set-Cookie'].split(';')[0]
        code,headers,data=self.request(stream,token=False,cookie=cookie)
        self.assertEqual(code,200);self.assertEqual(headers['Content-Type'],'image/jpeg')
        self.assertEqual(len(data),info['bytes']);self.assertTrue(data.startswith(b'\xff\xd8'))
        code,headers,data=self.request(stream,token=False,cookie=cookie,method='HEAD')
        self.assertEqual(code,200);self.assertEqual(data,b'');self.assertEqual(int(headers['Content-Length']),info['bytes'])
        self.assertEqual(self.request('/api/3d/panorama',{'id':row['id']},token=False,cookie=cookie)[0],403)
        self.fixture.missing=True
        self.assertEqual(self.request(stream,token=False,cookie=cookie)[0],400)
