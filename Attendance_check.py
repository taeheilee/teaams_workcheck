import requests
import re
from datetime import datetime
import json

# 1. 설정값 정의 (Configuration)
# ==============================================================================
MEETING_ICAL_URL = ""
HOLIDAY_ICAL_URL = ""
WEBHOOK_URL = ""

TARGET_PEOPLE = [
    "이태희", "팀원1", "팀원2"
]
# ==============================================================================


# 2. 유틸리티 함수 (Utility Functions)
# ==============================================================================
def parse_ical(ical_data: str) -> list[dict]:
    events = []
    current_event = None
    if not ical_data:
        return events
    lines = ical_data.strip().replace('\r\n', '\n').split('\n')
    for line in lines:
        line = line.strip()
        if line == "BEGIN:VEVENT":
            current_event = {}
        elif line == "END:VEVENT":
            if current_event is not None:
                events.append(current_event)
            current_event = None
        elif current_event is not None and ":" in line:
            key, value = line.split(":", 1)
            if ";" in key:
                key = key.split(";", 1)[0]
            current_event[key] = value
    return events

def clean_description(description: str) -> str:
    return re.sub(r'\s*\([^)]*\)', '', description)

def process_data(holiday_data: str, meeting_data: str) -> dict:
    today = datetime.now()
    today_date_string = today.strftime('%Y%m%d')
    holiday_events = parse_ical(holiday_data)
    meeting_events = parse_ical(meeting_data)
    
    holiday_summaries = []
    for event in holiday_events:
        dtstart = event.get('DTSTART', '')
        if dtstart.startswith(today_date_string):
            summary = event.get('SUMMARY', '')
            if any(person in summary for person in TARGET_PEOPLE) and "팀원B" not in summary:
                holiday_summaries.append(summary)

    work_summaries = []
    for event in meeting_events:
        dtstart = event.get('DTSTART', '')
        if dtstart.startswith(today_date_string):
            summary = event.get('SUMMARY', '')
            matched_people = [p for p in TARGET_PEOPLE if p in summary and "팀원B" not in summary]
            if matched_people:
                description = event.get('DESCRIPTION', '')
                cleaned_desc = clean_description(description)
                dtstart_val = event.get('DTSTART', '')
                dtend_val = event.get('END', '')
                start_time, end_time = "", ""
                if 'T' in dtstart_val and len(dtstart_val.split('T')[1]) >= 4:
                    time_part = dtstart_val.split('T')[1][:4]
                    start_time = f"{time_part[:2]}:{time_part[2:]}"
                if 'T' in dtend_val and len(dtend_val.split('T')[1]) >= 4:
                    time_part = dtend_val.split('T')[1][:4]
                    end_time = f"{time_part[:2]}:{time_part[2:]}"
                time_range = f"{start_time}~{end_time}" if start_time and end_time else "종일"
                people_list = ",".join(matched_people)
                work_summaries.append(f"[{cleaned_desc}, {time_range}] [외근] {people_list}")
    
    formatted_date = today.strftime('%y년 %m월 %d일')
    holiday_summary_string = "<br>".join(holiday_summaries) if holiday_summaries else "휴가 일정이 없습니다."
    work_summary_string = "<br><br>".join(work_summaries) if work_summaries else "외근 일정이 없습니다."
    
    result = {
        "attachments": [
            {
                "contentType": "application/json",
                "content": {
                    "dtstart": formatted_date,
                    "holiday_summary": holiday_summary_string,
                    "work_summary": work_summary_string,
                    "debug_info": {
                        "total_events": len(holiday_events) + len(meeting_events),
                        "filtered_work": len(work_summaries),
                        "filtered_holiday": len(holiday_summaries),
                        "today_date_string": today_date_string
                    }
                }
            }
        ]
    }
    return result
# ==============================================================================


# 3. 메인 실행 로직 (Main Execution Logic)
# ==============================================================================
# ✅ [수정된 부분] def main(): -> def main(args):
# NCP Cloud Function은 항상 인자(args)를 전달하므로, 이를 받도록 수정합니다.
def main(args):
    """
    전체 워크플로우를 실행하는 메인 함수
    """
    try:
        print("✅ 1. iCal 데이터를 가져옵니다...")
        holiday_response = requests.get(HOLIDAY_ICAL_URL)
        meeting_response = requests.get(MEETING_ICAL_URL)
        holiday_response.raise_for_status()
        meeting_response.raise_for_status()
        holiday_data = holiday_response.text
        meeting_data = meeting_response.text
        print("   - 데이터 가져오기 성공!")
        
        print("✅ 2. 데이터를 처리합니다...")
        webhook_payload = process_data(holiday_data, meeting_data)
        print("   - 데이터 처리 완료.")
        print("\n--- 보낼 데이터 미리보기 ---")
        print(json.dumps(webhook_payload, indent=2, ensure_ascii=False))
        print("--------------------------\n")

        print("✅ 3. 웹훅을 전송합니다...")
        headers = {'Content-Type': 'application/json'}
        webhook_response = requests.post(WEBHOOK_URL, json=webhook_payload, headers=headers)
        webhook_response.raise_for_status()
        print(f"🚀 웹훅 전송 성공! (상태 코드: {webhook_response.status_code})")
        
        # Cloud Function은 실행 결과를 dict 형태로 반환하는 것이 일반적입니다.
        return {"status": "success", "statusCode": webhook_response.status_code}

    except requests.exceptions.RequestException as e:
        print(f"❌ [에러] HTTP 요청 중 문제가 발생했습니다: {e}")
        return {"status": "error", "message": str(e)}
    except Exception as e:
        print(f"❌ [에러] 스크립트 실행 중 예외가 발생했습니다: {e}")
        return {"status": "error", "message": str(e)}

# 로컬 테스트를 위한 부분 (Cloud Function 환경에서는 실행되지 않음)
if __name__ == "__main__":
    main({})
# ==============================================================================
