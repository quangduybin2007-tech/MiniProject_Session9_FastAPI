from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

app = FastAPI(title="Team Task Management API")

# ==============================================================================
# IN-MEMORY DATABASE
# ==============================================================================
tasks_db: List[Dict[str, Any]] = [
    {
        "id": 1,
        "title": "Thiet ke database Shop AI",
        "description": "Xay dung bang va toi uu index",
        "assignee": "QuyDev",
        "priority": 1,
        "status": "todo",
        "created_at": "2026-07-01T09:00:00Z",
    },
    {
        "id": 2,
        "title": "Code bo API Authen",
        "description": "Trien khai filter verify JWT token",
        "assignee": "FixerQ",
        "priority": 2,
        "status": "done",
        "created_at": "2026-07-01T10:00:00Z",
    },
]

# Counter dùng để tự động tăng ID khi tạo mới task
current_id = 2


# ==============================================================================
# HELPER FUNCTION FOR UNIFIED RESPONSE
# ==============================================================================
def create_unified_envelope(
    status_code: int,
    message: str,
    data: Any = None,
    error: Optional[str] = None,
    path: str = "",
) -> Dict[str, Any]:
    """Tạo cấu trúc phản hồi đồng nhất gồm đúng 6 trường bắt buộc."""
    return {
        "statusCode": status_code,
        "message": message,
        "data": data,
        "error": error,
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "path": path,
    }


# ==============================================================================
# PYDANTIC SCHEMAS (VALIDATION LAYER)
# ==============================================================================
class TaskCreateSchema(BaseModel):
    title: str = Field(..., min_length=3, max_length=100)
    description: str = Field(...)
    assignee: str = Field(...)
    priority: int = Field(..., ge=1, le=5)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        if not value or value.strip() == "":
            raise ValueError("Mô tả không được để trống hoặc gửi chuỗi rỗng.")
        return value

    @field_validator("assignee")
    @classmethod
    def validate_assignee(cls, value: str) -> str:
        # Loại bỏ khoảng trắng thừa theo yêu cầu không chứa khoảng trắng thừa
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Người thực hiện không được để trống.")
        return cleaned


class TaskStatusUpdateSchema(BaseModel):
    status: str = Field(...)

    @field_validator("status")
    @classmethod
    def validate_status(cls, value: str) -> str:
        allowed_statuses = ["todo", "in_progress", "done"]
        if value not in allowed_statuses:
            raise ValueError(
                f"Trạng thái không hợp lệ. Chỉ chấp nhận: {', '.join(allowed_statuses)}"
            )
        return value


# ==============================================================================
# CORE BUSINESS LOGIC FUNCTIONS (PURE FUNCTIONS)
# ==============================================================================
def calculate_team_metrics() -> Tuple[int, int, float]:
    """Hàm xử lý tính toán thuần túy phục vụ thống kê (Yêu cầu hàm có giá trị return Tuple)."""
    total_tasks = len(tasks_db)
    if total_tasks == 0:
        return (0, 0, 0.0)

    completed_tasks = sum(1 for task in tasks_db if task["status"] == "done")
    completion_rate_percentage = round((completed_tasks / total_tasks) * 100, 1)

    return (total_tasks, completed_tasks, completion_rate_percentage)


# ==============================================================================
# GLOBAL EXCEPTION HANDLERS
# ==============================================================================
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Bẫy lỗi validation dữ liệu đầu vào tự động từ FastAPI Gateway (422 Unprocessable Entity)."""
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    envelope = create_unified_envelope(
        status_code=status_code,
        message="Lỗi: Dữ liệu đầu vào không hợp lệ hoặc sai định dạng quy định!",
        data=None,
        error="ERR-VAL-422: Validation error at Request Body fields constraint layout.",
        path=request.url.path,
    )
    return JSONResponse(status_code=status_code, content=envelope)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Bẫy các lỗi HTTPException được raise chủ động trong các endpoint nghiệp vụ."""
    # Custom error code mapping dựa trên cấu trúc đề bài yêu cầu
    error_detail = str(exc.detail)
    envelope = create_unified_envelope(
        status_code=exc.status_code,
        message=exc.detail if "Lỗi:" in error_detail else f"Lỗi: {exc.detail}",
        data=None,
        error=getattr(exc, "internal_error_code", f"ERR-HTTP-{exc.status_code}"),
        path=request.url.path,
    )
    return JSONResponse(status_code=exc.status_code, content=envelope)


@app.exception_handler(Exception)
async def global_runtime_exception_handler(request: Request, exc: Exception):
    """Bẫy lỗi Runtime tập trung (Bảo mật OWASP A05 - Triệt tiêu Stack Trace thô)."""
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    envelope = create_unified_envelope(
        status_code=status_code,
        message="Hệ thống đã xảy ra sự cố bất ngờ. Vui lòng liên hệ Admin!",
        data=None,
        error=f"ERR-INTERNAL-500: {str(exc)}",
        path=request.url.path,
    )
    return JSONResponse(status_code=status_code, content=envelope)


# ==============================================================================
# API ENDPOINTS (PATH OPERATION FUNCTIONS)
# ==============================================================================


@app.get("/tasks", status_code=status.HTTP_200_OK)
def get_all_tasks(request: Request, status: Optional[str] = None):
    """Chức năng 1: Xem danh sách công việc hiện có (Hỗ trợ query lọc status)."""
    filtered_tasks = tasks_db

    if status:
        filtered_tasks = [
            task for task in tasks_db if task["status"] == status.lower()
        ]

    envelope = create_unified_envelope(
        status_code=200,
        message="Lấy danh sách công việc thành công!",
        data=filtered_tasks,
        error=None,
        path=request.url.path,
    )
    return envelope


@app.post("/tasks", status_code=status.HTTP_201_CREATED)
def create_task(request: Request, task_in: TaskCreateSchema):
    """Chức năng 2: Tạo mới công việc nhóm (Chặn trùng title)."""
    global current_id

    # Ràng buộc logic nghiệp vụ: Kiểm tra trùng tiêu đề
    for task in tasks_db:
        if task["title"].strip().lower() == task_in.title.strip().lower():
            # Tạo instance HTTPException đặc biệt để truyền mã lỗi nội bộ lên handler
            exc = HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Lỗi: Tiêu đề công việc này đã tồn tại trong nhóm!",
            )
            setattr(
                exc,
                "internal_error_code",
                "ERR-TASK-01: Task conflict: Title field duplicates an existing record.",
            )
            raise exc

    # Tự động tăng ID và sinh metadata
    current_id += 1
    new_task = {
        "id": current_id,
        "title": task_in.title,
        "description": task_in.description,
        "assignee": task_in.assignee,
        "priority": task_in.priority,
        "status": "todo",  # Mặc định ban đầu
        "created_at": datetime.now(timezone.utc)
        .isoformat()
        .replace("+00:00", "Z"),
    }

    tasks_db.append(new_task)

    envelope = create_unified_envelope(
        status_code=201,
        message="Khởi tạo công việc mới thành công!",
        data=new_task,
        error=None,
        path=request.url.path,
    )
    return envelope


@app.put("/tasks/{task_id}", status_code=status.HTTP_200_OK)
def update_task_status(
    request: Request, task_id: int, status_in: TaskStatusUpdateSchema
):
    """Chức năng 3: Cập nhật trạng thái tiến độ công việc."""
    target_task = None
    for task in tasks_db:
        if task["id"] == task_id:
            target_task = task
            break

    # Ràng buộc 1: Nếu không tìm thấy task_id
    if not target_task:
        exc = HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy công việc với ID {task_id}",
        )
        setattr(
            exc,
            "internal_error_code",
            f"ERR-TASK-03: Task Resource with ID {task_id} not found.",
        )
        raise exc

    # Ràng buộc 2: Nếu đã ở trạng thái "done" trước đó thì không được cập nhật lùi
    if target_task["status"] == "done":
        exc = HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Công việc đã hoàn thành (done), không thể thay đổi trạng thái nữa!",
        )
        setattr(
            exc,
            "internal_error_code",
            "ERR-TASK-04: State transition conflict: Completed tasks are locked.",
        )
        raise exc

    # Thực hiện cập nhật trạng thái mới
    target_task["status"] = status_in.status

    envelope = create_unified_envelope(
        status_code=200,
        message="Cập nhật tiến độ công việc thành công!",
        data=target_task,
        error=None,
        path=request.url.path,
    )
    return envelope


@app.get("/tasks/analytics/dashboard", status_code=status.HTTP_200_OK)
def get_dashboard_analytics(request: Request):
    """Chức năng 4: Endpoint điều phối gọi hàm tính toán thuần túy và bọc JSON phản hồi."""
    # Gọi hàm xử lý nghiệp vụ nội bộ lấy Tuple
    total_tasks, completed_tasks, completion_rate_percentage = (
        calculate_team_metrics()
    )

    data_response = {
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "completion_rate_percentage": completion_rate_percentage,
    }

    envelope = create_unified_envelope(
        status_code=200,
        message="Lấy số liệu thống kê hiệu suất nhóm thành công!",
        data=data_response,
        error=None,
        path=request.url.path,
    )
    return envelope