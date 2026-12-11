"""Streamlit dashboard for AI Music Video Studio."""
import httpx
import streamlit as st

from frontend.components.api_client import (
    create_project,
    get_generation_job,
    list_projects,
    retrieve_generation_result,
    submit_generation,
)

st.set_page_config(page_title="AI Music Video Studio", page_icon="🎬", layout="wide")

st.title("🎬 AI Music Video Studio")
st.caption("Plan a music video, organize its assets, and prepare remote generation jobs.")

page = st.sidebar.radio("Studio", ["Projects", "Song Upload", "Character Studio", "Storyboard", "Video Generation", "Video Editor"])

if page == "Projects":
    st.header("Projects")
    with st.form("new_project", clear_on_submit=True):
        name = st.text_input("Project name", placeholder="e.g. Midnight Drive")
        description = st.text_area("Description", placeholder="Optional notes about the video")
        submitted = st.form_submit_button("Create project", type="primary")
    if submitted:
        if not name.strip():
            st.error("Enter a project name.")
        else:
            try:
                project = create_project(name.strip(), description.strip() or None)
                st.success(f"Created {project['name']}.")
            except httpx.ConnectError:
                st.error("The API is not running. Start FastAPI in the other terminal, then refresh this page.")
            except httpx.HTTPStatusError as exc:
                st.error(f"Project could not be created: {exc.response.text}")
    try:
        projects = list_projects()
        if projects:
            st.dataframe(projects, use_container_width=True, hide_index=True)
        else:
            st.info("No projects yet. Create one above to get started.")
    except httpx.ConnectError:
        st.warning("Start the FastAPI backend to load and create projects.")
    except httpx.HTTPError as exc:
        st.error(f"Could not load projects: {exc}")
elif page == "Video Generation":
    st.header("Video Generation")
    st.caption("Generate a short Wan 2.2 clip guided by your reference image and Stand-In identity conditioning.")
    try:
        projects = list_projects()
    except httpx.ConnectError:
        st.warning("Start the FastAPI backend to prepare generation jobs.")
        projects = []
    except httpx.HTTPError as exc:
        st.error(f"Could not load projects: {exc}")
        projects = []

    if projects:
        project_by_label = {f"{p['name']} (#{p['id']})": p for p in projects}
        project_label = st.selectbox("Project", list(project_by_label))
        project = project_by_label[project_label]
        with st.form("standin_generation", clear_on_submit=False):
            reference = st.file_uploader("Character reference image", type=["jpg", "jpeg", "png", "webp"])
            prompt = st.text_area("Scene prompt", placeholder="Describe the action, setting, camera, and lighting")
            negative_prompt = st.text_input("Avoid (optional)", placeholder="blurry, distorted face, text")
            col1, col2 = st.columns(2)
            with col1:
                steps = st.slider("Inference steps", 1, 40, 20)
            with col2:
                seed = st.number_input("Seed", min_value=0, max_value=2**31 - 1, value=0, step=1)
            generate = st.form_submit_button("Queue Stand-In video", type="primary")
        if generate:
            if reference is None:
                st.error("Upload a reference image first.")
            elif not prompt.strip():
                st.error("Write a scene prompt first.")
            else:
                try:
                    job = submit_generation(
                        project["id"], prompt.strip(), negative_prompt.strip(), int(steps), int(seed),
                        reference.name, reference.getvalue(), reference.type or "image/png",
                    )
                    st.session_state["standin_job_id"] = job["id"]
                    st.session_state.pop("standin_job_status", None)
                    st.session_state.pop("standin_clip", None)
                    st.session_state.pop("standin_video_bytes", None)
                    st.success(f"Generation job #{job['id']} queued.")
                except httpx.ConnectError:
                    st.error("The API is not running. Start FastAPI in the other terminal.")
                except httpx.HTTPStatusError as exc:
                    try:
                        detail = exc.response.json().get("detail", exc.response.text)
                    except ValueError:
                        detail = exc.response.text
                    st.error(str(detail))
        active_job_id = st.session_state.get("standin_job_id")
        if active_job_id:
            st.divider()
            st.subheader(f"Job #{active_job_id}")
            if st.button("Refresh status"):
                try:
                    job = get_generation_job(active_job_id)
                    st.session_state["standin_job_status"] = job
                except httpx.HTTPError as exc:
                    st.error(f"Could not check the RunPod job: {exc}")
            job = st.session_state.get("standin_job_status")
            if job:
                st.write(f"Status: **{job['status']}**")
                if job.get("error_message"):
                    st.error(job["error_message"])
            if job and job.get("status") == "completed":
                if st.button("Download result to this project"):
                    try:
                        clip, video_bytes = retrieve_generation_result(active_job_id)
                        st.session_state["standin_clip"] = clip
                        st.session_state["standin_video_bytes"] = video_bytes
                    except httpx.HTTPError as exc:
                        st.error(f"Could not retrieve the generated clip: {exc}")
            if st.session_state.get("standin_video_bytes"):
                st.video(st.session_state["standin_video_bytes"])
    else:
        st.info("Create a project first, then return here to generate a scene.")
elif page == "Video Editor":
    st.header(page)
    st.info("Timeline assembly, music sync, and MP4 export are planned for a later phase.")
    st.caption("Phase 1 foundation")
else:
    st.header(page)
    messages = {
        "Song Upload": "Song upload and analysis are planned for Phase 2.",
        "Character Studio": "Character references and appearance settings are planned for Phase 3.",
        "Storyboard": "Scene planning and editable prompts are planned for Phase 3.",
    }
    st.info(messages[page])
    st.caption("Phase 1 foundation")
