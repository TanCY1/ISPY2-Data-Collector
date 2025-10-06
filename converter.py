from io import BytesIO
from zipfile import ZipFile
from pydicom import dcmread
import numpy as np
import nibabel as nib
from tqdm import tqdm

def getAffine(dicom):
    px, py = dicom.PixelSpacing
    dz = float(dicom.SpacingBetweenSlices)
    orient = dicom.ImageOrientationPatient
    row_cosine = np.array(orient[0:3])
    col_cosine = np.array(orient[3:6])
    slice_cosine = np.cross(row_cosine,col_cosine)
    origin = dicom.ImagePositionPatient
    
    affine = np.eye(4)
    affine[0:3, 0] = row_cosine * px
    affine[0:3, 1] = col_cosine * py
    affine[0:3, 2] = slice_cosine * dz
    affine[0:3, 3] = origin
    #print(affine)
    return affine

def dicomMRDicomsToNIfTI(dicoms,affine,file_path:str):
    phases = {} 
    for dcm in dicoms:
        phase = int(dcm.TemporalPositionIdentifier)  # convert IS to int
        if phase not in phases:
            phases[phase] = []
        phases[phase].append(dcm)

    # Sort slices within each phase by InstanceNumber
    for phase in phases:
        phases[phase].sort(key=lambda x: int(x.InstanceNumber))

    # Stack into a 4D array: (rows, cols, slices, time)
    volume = np.stack([
    np.stack([s.pixel_array for s in phases[p]], axis=-1)
    for p in sorted(phases)], axis=-1)

    tqdm.write("Volume shape (rows, cols, slices, time): "+str(volume.shape))

    # Create 4D NIfTI
    nifti_img = nib.Nifti2Image(volume, affine)
    nib.save(nifti_img,file_path)

    
def dicomSEGZipToNIfTI(seg,affine,file_path):
    if len(seg.SegmentSequence)!=1:
        raise
    mask = seg.pixel_array
    img = nib.Nifti2Image(mask,affine)
    nib.save(img,file_path)
    
def dicomZipToNIfTI(MRZipBytes:BytesIO,SEGZipBytes:BytesIO,MR_file_path,SEG_file_path):
    with ZipFile(MRZipBytes,"r") as zip_ref:
        MRDicoms = [dcmread(BytesIO(zip_ref.read(f))) for f in zip_ref.namelist() if f.endswith(".dcm")]
    affine = getAffine(MRDicoms[0])
    dicomMRDicomsToNIfTI(MRDicoms,affine,MR_file_path)
    with ZipFile(SEGZipBytes,"r") as zip_ref:
        seg = [dcmread(BytesIO(zip_ref.read(f))) for f in zip_ref.namelist() if f.endswith(".dcm")][0]
    dicomSEGZipToNIfTI(seg,affine,SEG_file_path)
    
    