import os
import numpy as np
import fitsio


class DataLoader:

    def __init__(self, skel, synced_dir, pl_dir, metric, psf_crop, cx, cy):

        self.skel = skel
        self.synced_dir = synced_dir
        self.pl_dir = pl_dir
        self.metric = metric

        self.crop = psf_crop
        self.cx = cx
        self.cy = cy

    def get_frames(self, bx, by):
        return self.skel[bx, by]

    def load_frame(self, bx, by, t):

        frames = self.skel[bx, by]

        datacube, frame_index = frames[t]

        psf_path = os.path.join(
            self.synced_dir,
            f"synced_FP_{datacube}.fits"
        )

        pl_path = os.path.join(
            self.pl_dir,
            f"{datacube}.fits"
        )

        with fitsio.FITS(psf_path) as f:
            psf = f[0][frame_index, :, :][0]

        with fitsio.FITS(pl_path) as f:
            pl = f[0][frame_index, :, :][0]

        xmin = int(self.cx - self.crop // 2)
        xmax = int(self.cx + self.crop // 2)

        ymin = int(self.cy - self.crop // 2)
        ymax = int(self.cy + self.crop // 2)

        psf = psf[ymin:ymax, xmin:xmax]

        psf = psf - psf.min()
        if psf.max() > 0:
            psf /= psf.max()

        return psf, pl