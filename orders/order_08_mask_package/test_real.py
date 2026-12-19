"""Regression checks for local photo inference and temporal evidence."""
from io import BytesIO
from unittest import TestCase, main
from unittest.mock import patch
from PIL import Image, ImageChops
import app
import vision


class RealScenes(TestCase):
    def test_photos(self):
        for name in app.REAL:
            data=(app.BASE/'real_samples'/name).read_bytes()
            result=vision.analyze(data)
            self.assertEqual(result['model'],'yolov8s.onnx')
            self.assertGreater(result['people'],0)
            self.assertEqual(result['reasons'],[])
            objects=result['detections']
            if name=='real_attire.png':
                self.assertTrue(any(o.get('head') and o['head']['brim'] for o in objects))
            else:
                self.assertIn(('suitcase','无紧邻行人'),[(o['class_name'],o.get('relation')) for o in objects])
                self.assertTrue(any(o.get('relation')=='普通小件' and o['ratio']<.42 for o in objects))

    def test_relative_motion(self):
        def box(cid,x,y,w,h):
            return dict(class_id=cid,bbox=[x,y,x+w,y+h],height=h,width=w,center=[x+w/2,y+h/2])
        im=Image.open(app.BASE/'real_samples/real_luggage.png').convert('RGB').resize((800,450))
        buf=BytesIO()
        im.save(buf,'WEBP',save_all=True,append_images=[ImageChops.offset(im,k,0) for k in (2,4)],duration=300)
        for follows in (True,False):
            frames=[dict(elapsed_ms=1,detections=[box(0,200+x,50,90,300),
                    box(28,285+(x if follows else 0),190,75,155)]) for x in (0,36,72)]
            with patch.object(vision.core,'detect_objects',side_effect=frames) as detect:
                result=vision.analyze(buf.getvalue())
                self.assertEqual(detect.call_count,3)
                self.assertEqual(bool(result['reasons']),follows)

    def test_skip_before_inference(self):
        with patch.object(app,'settings',return_value={'active':True}), patch.object(app,'analyze') as analyze:
            self.assertEqual(app.inspect_clip(b'skip',True),dict(status='excluded',reasons=[]))
            analyze.assert_not_called()


if __name__=='__main__':
    main()
