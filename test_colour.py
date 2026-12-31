# SPDX-License-Identifier: GPL-3.0-or-later
"""Compile the actual patch helpers and verify colour conversion without USB."""
from pathlib import Path
import subprocess
import tempfile
import unittest


class Colour(unittest.TestCase):
    def test_driver_chart(self):
        patch = Path(__file__).with_name('ix2500.patch').read_text()
        helpers = '\n'.join(line[1:] for line in patch.splitlines() if line.startswith('+'))
        helpers = helpers[helpers.index('static int\nix2500_decode'):helpers.index('/* Use separate scanner windows')]
        source = '#include <stdlib.h>\n#include <string.h>\n#include <assert.h>\n' + helpers + """
int main(void) {
    enum { size = 7440*3508 };
    static unsigned char data[size], back[size];
    const unsigned char chart[][3] = {{245,112,35},{220,40,32},{25,85,210},{128,128,128},{255,255,255}};
    int x, y, c;
    for (y=0; y<3508; ++y)
      for (x=0; x<2480; ++x)
        for (c=0; c<3; ++c)
          data[y*7440+3*x+c] = chart[x/496][2-c];
    memcpy(back,data,size);
    assert(ix2500_decode(data,size)==0);
    assert(!ix2500_front_rgb(back,size,0,0));
    assert(!ix2500_front_rgb(data,size-1,1,0));
    assert(!memcmp(data,back,size));
    assert(ix2500_front_rgb(data,size,1,0));
    assert(ix2500_same_frame(data,back,size));
    back[size-1] ^= 1;
    assert(!ix2500_same_frame(data,back,size));
    for (y=0; y<3508; ++y)
      for (x=0; x<2480; ++x)
        assert(!memcmp(data+y*7440+3*x,chart[x/496],3));
    for (y=0; y<3508; ++y)
      for (x=0; x<2464; ++x)
        for (c=0; c<3; ++c)
          back[y*7392+c*2464+x] = 255-chart[x/496][c];
    int width = ix2500_decode(back,size);
    assert(width==2464);
    assert(!ix2500_front_rgb(back,size,0,width));
    assert(!ix2500_front_rgb(back,size,1,width));
    for (y=0; y<3508; ++y)
      for (x=0; x<2464; ++x)
        assert(!memcmp(back+y*7392+3*x,chart[x/496],3));
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp)/'chart'
            subprocess.run(['cc','-std=c99','-O2','-x','c','-','-o',executable],
                           text=True, input=source, check=True)
            subprocess.run([executable], check=True)

    def test_legacy_copy(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest('Pillow needed for legacy recovery')
        from recover_colour import recover
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)/'raw'
            raw.mkdir()
            front = raw/'side-0001.png'
            back = raw/'side-0002.png'
            Image.new('RGB',(2480,3508),(35,112,245)).save(front)
            Image.new('RGB',(2464,3508),(220,40,32)).save(back)
            log = raw/'scan.log'
            legacy = """iX2500: sequential duplex, reading front window
iX2500: retaining original RGB layout
Scanned page 1. (scanner status = 5)
iX2500: sequential duplex, reading back window
iX2500: decoded planar RGB, width=2464
iX2500: duplex pixels distinct
Scanned page 2. (scanner status = 5)
scanimage: sane_start: Document feeder out of documents
Batch terminated, 2 pages scanned
"""
            log.write_text(legacy)
            dest = Path(tmp)/'new'
            self.assertEqual(recover(raw,dest),[1])
            with Image.open(dest/'raw'/front.name) as img:
                self.assertEqual(img.getpixel((0,0)), (245,112,35))
            with Image.open(front) as img:
                self.assertEqual(img.getpixel((0,0)), (35,112,245))
            self.assertEqual((dest/'raw'/back.name).read_bytes(),back.read_bytes())
            with self.assertRaises(ValueError):
                recover(dest/'raw',Path(tmp)/'twice')
            log.write_text(legacy.replace('retaining original RGB layout','converted packed front BGR to RGB'))
            with self.assertRaisesRegex(ValueError,'already corrected'):
                recover(raw,Path(tmp)/'already')
