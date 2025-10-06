import requests
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
from io import BytesIO
from converter import *
from tqdm import tqdm


# 1. Get all patients in I-SPY2
patients_url = "https://services.cancerimagingarchive.net/nbia-api/services/v1/getPatient"
studies_url = "https://services.cancerimagingarchive.net/nbia-api/services/v1/getPatientStudy"
series_url = "https://services.cancerimagingarchive.net/nbia-api/services/v1/getSeries"
download_url = "https://services.cancerimagingarchive.net/nbia-api/services/v1/getImage"

patients = requests.get(patients_url, params={"Collection": "ISPY2"}).json()

PatientIds = sorted([p["PatientId"] for p in patients])

skipped = []

def download_series(DCE,mask,studyDir):
    series_uid = DCE["SeriesInstanceUID"]
    DCE_series_desc = DCE["SeriesDescription"].replace(":", "")
    r = requests.get(download_url, params={"SeriesInstanceUID": series_uid}, stream=True)
    MRZipBytes = BytesIO()

    for chunk in r.iter_content(chunk_size=1024*1024):
        MRZipBytes.write(chunk)
    MRZipBytes.seek(0)
    series_uid = mask["SeriesInstanceUID"]
    SEG_series_desc = mask["SeriesDescription"].replace(":", "")
    r = requests.get(download_url, params={"SeriesInstanceUID": series_uid}, stream=True)
    SEGZipBytes = BytesIO()
    for chunk in r.iter_content(chunk_size=1024*1024):
        SEGZipBytes.write(chunk)
    SEGZipBytes.seek(0)
    dicomZipToNIfTI(MRZipBytes,
                    SEGZipBytes,
                    os.path.join(studyDir,f"{DCE_series_desc}.nii.bz2"),
                    os.path.join(studyDir,f"{SEG_series_desc}.nii.bz2"))
    
    tqdm.write(f"Downloaded {mask['PatientID']} {mask['StudyDesc']}")

def download_patient_series(PatientId,patient_path):
    studies = requests.get(studies_url, params={"Collection": "ISPY2", "PatientID": PatientId}).json()
    studies  = [s for s in studies if s["StudyDescription"] in {"ISPY2_MRI_T0","ISPY2_MRI_T3"}]
    if len(studies)!=2:
        tqdm.write(f"Skipping {PatientId}")
        skipped.append(PatientId)
        return
    for study in studies:
        serieses = requests.get(series_url, params={"StudyInstanceUID": study["StudyInstanceUID"]}).json()
        studyDir = os.path.join(patient_path,study["StudyDescription"])
        os.makedirs(studyDir, exist_ok=True)
        DCE = [s for s in serieses if "original DCE" in s["SeriesDescription"]][0]
        mask = [s for s in serieses if "Analysis Mask" in s["SeriesDescription"]][0]
        download_series(DCE,mask,studyDir)

def parallel_download():
    print("Starting Download")
    futures=[]
    with ThreadPoolExecutor(max_workers=64) as executor:
        for PatientId in PatientIds[301:400]:
            futures.append(executor.submit(download_patient_series,PatientId,f"ISPY2_T0_T3_DCE/{PatientId}"))
        with tqdm(total=len(futures), position=0) as pbar:
            for future in as_completed(futures):
                pbar.update(1)  # updates bar only when a future completes
    print(f"{skipped=}")

    
def download():
    print("Starting Download")
    for PatientId in PatientIds[16:17]:
        download_patient_series(PatientId,f"test/{PatientId}")    
    print(f"{skipped=}")
        
from pyinstrument import Profiler

def main():
    parallel_download()
    

    

if __name__ == "__main__":
    main()