"""Small UI helpers shared by every screen."""
import streamlit as st


def show_table(df, empty_msg="No rows found."):
    if df.empty:
        st.info(empty_msg)
    else:
        st.dataframe(df, hide_index=True)


def pick(label, df, id_col, text_fn, key, allow_none=False, none_label="(none)"):
    """A dropdown built from a DataFrame. Returns the chosen id as a plain int (or None)."""
    ids = [int(x) for x in df[id_col]]
    labels = {int(r[id_col]): text_fn(r) for _, r in df.iterrows()}
    options = ([None] if allow_none else []) + ids
    if not options:
        st.warning(f"Nothing to choose for {label.lower()} yet.")
        return None
    return st.selectbox(label, options, key=key,
                        format_func=lambda i: none_label if i is None else labels[i])


def done(msg):
    """Remember a success message, then reload the page so every table shows the change."""
    st.session_state["flash"] = msg
    st.rerun()


def show_flash():
    if "flash" in st.session_state:
        st.success(st.session_state.pop("flash"))


def db_error(e):
    """Show a MySQL error (e.g. a failed CHECK or UNIQUE constraint) instead of crashing."""
    st.error(f"Database error: {getattr(e, 'msg', e)}")
